"""Repository-standard conformance tests.

These tests read real tracked files (no mocks, no network) and enforce the
docxology public-repository standard surfaces: required documentation,
manuscript file contracts, version consistency, and API/verification surfaces.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import tomllib
from pathlib import Path
from urllib.parse import unquote

import pytest
from scripts import standard_manuscript as standard

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = (
    "README.md",
    "LICENSE",
    "CITATION.cff",
    "CHANGELOG.md",
    "AGENTS.md",
    "CONTRIBUTING.md",
    "pyproject.toml",
    "docs/README.md",
    "docs/documentation-index.md",
    "docs/repository-standard.md",
    "docs/verification.md",
    "docs/manuscript/README.md",
    "docs/manuscript/config.yaml",
    "docs/manuscript/references.bib",
    "docs/api/README.md",
)

PLACEHOLDER = re.compile(r"\{\{[^{}]+\}\}|<<[A-Z][A-Z0-9_]+>>")
IMAGE_LINK = re.compile(r"!\[.*?\]\(([^)\n]+)\)", re.DOTALL)
VERSION = re.compile(
    r"^(?:\d{4}\.\d{1,2}\.\d{1,2}(?:\.\d+)?|\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?)$"
)


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _manuscript_files(config_text: str) -> list[str]:
    files: list[str] = []
    in_files = False
    for line in config_text.splitlines():
        if re.match(r"^files:\s*$", line):
            in_files = True
            continue
        if in_files:
            if line.startswith((" ", "\t", "-")):
                match = re.match(r"^\s*-\s*[\"']?([^\"'\s#]+)[\"']?", line)
                if match:
                    files.append(match.group(1))
                continue
            if line.strip() and not line.lstrip().startswith("#"):
                break
    return files


def _paper_version(config_text: str) -> str | None:
    in_paper = False
    for line in config_text.splitlines():
        if re.match(r"^paper:\s*$", line):
            in_paper = True
            continue
        if in_paper:
            if line and not line.startswith((" ", "\t")):
                break
            match = re.match(r"^\s+version:\s*[\"']?([^\"'\s#]+)", line)
            if match:
                return match.group(1)
    return None


def test_required_files_exist() -> None:
    missing = [
        rel
        for rel in REQUIRED_FILES
        if not (ROOT / rel).is_file() or (ROOT / rel).stat().st_size == 0
    ]
    assert not missing, f"missing required standard files: {missing}"


def test_docs_layout_and_guides() -> None:
    for rel in (
        "docs",
        "docs/manuscript",
        "docs/api",
        "docs/guides",
        "tests",
        ".github/workflows",
    ):
        assert (ROOT / rel).is_dir(), rel
    guides = sorted((ROOT / "docs/guides").glob("*.md"))
    assert len(guides) >= 2, guides


def test_readme_mentions_standard_surfaces() -> None:
    text = _read("README.md").lower()
    for token in ("docs/", "test", "license", "citation"):
        assert token in text, f"README does not mention {token!r}"


def test_manuscript_contract() -> None:
    config = _read("docs/manuscript/config.yaml")
    assert "paper:" in config
    assert "title:" in config
    assert _paper_version(config), "paper.version missing from docs/manuscript/config.yaml"
    files = _manuscript_files(config)
    assert files, "config.yaml files list is empty"
    assert len(files) == len(set(files))
    base = ROOT / "docs" / "manuscript"
    for name in files:
        assert Path(name).parent == Path("resolved")
        path = (base / name).resolve()
        assert path.is_relative_to(base.resolve()), f"section escapes manuscript dir: {name}"
        assert path.is_file(), f"missing section: {name}"
        assert path.stat().st_size > 0, f"empty section: {name}"
        text = path.read_text(encoding="utf-8")
        assert not PLACEHOLDER.search(text), f"unresolved placeholder in {name}"
        assert "withheld in this review" not in text
        assert "-withheld.png" not in text
        for link in IMAGE_LINK.findall(text):
            figure = (path.parent / unquote(link)).resolve(strict=True)
            assert figure.parent == ROOT / "output/figures"
            assert figure.is_file()


def test_version_consistency() -> None:
    project = tomllib.loads(_read("pyproject.toml")).get("project", {})
    version = project.get("version")
    assert isinstance(version, str), version
    assert VERSION.match(version), version
    citation = re.search(r'^version:\s*["\']?([^"\'\s#]+)', _read("CITATION.cff"), re.MULTILINE)
    assert citation is not None, "CITATION.cff version missing"
    assert citation.group(1) == version, f"CITATION.cff version != {version}"
    changelog = _read("CHANGELOG.md")
    headings = [m.group(1) for m in re.finditer(r"^##\s+\[?([^\]\s]+)\]?", changelog, re.MULTILINE)]
    released = [h for h in headings if h.lower() != "unreleased"]
    assert released, "CHANGELOG has no released version heading"
    assert released[0] == version, f"newest CHANGELOG heading {released[:1]} != {version}"
    config = _read("docs/manuscript/config.yaml")
    assert _paper_version(config), "manuscript paper.version missing"
    package_json = ROOT / "package.json"
    if package_json.is_file():
        assert json.loads(package_json.read_text(encoding="utf-8")).get("version") == version
    version_file = ROOT / "VERSION"
    if version_file.is_file():
        assert version_file.read_text(encoding="utf-8").strip() == version
    cargo = ROOT / "Cargo.toml"
    if cargo.is_file():
        match = re.search(
            r'^version\s*=\s*"([^"]+)"', cargo.read_text(encoding="utf-8"), re.MULTILINE
        )
        assert match is not None, "Cargo workspace version missing"
        assert match.group(1) == version, "Cargo workspace version != package version"


def test_api_and_verification_surfaces() -> None:
    assert (ROOT / "docs/api/README.md").read_text(encoding="utf-8").strip()
    assert (ROOT / "docs/verification.md").read_text(encoding="utf-8").strip()
    workflow_dir = ROOT / ".github/workflows"
    workflows = list(workflow_dir.glob("*.yml")) + list(workflow_dir.glob("*.yaml"))
    assert workflows, "no CI workflow"
    assert any("test" in p.read_text(encoding="utf-8").lower() for p in workflows)


def _copy_inputs(root: Path, *, synthetic: bool = False) -> Path:
    """Use only the documented public inputs. In particular, omit resolved pages."""
    pytest.importorskip("yaml")
    base = ROOT / "docs/manuscript"
    names = _manuscript_files(_read("docs/manuscript/config.yaml"))
    sources = [base / Path(name).name for name in names]
    figures = {
        (source.parent / link).resolve(strict=True)
        for source in sources
        for link in IMAGE_LINK.findall(source.read_text(encoding="utf-8"))
        if not synthetic or Path(link).name not in standard.published_reader.FIGURES
    }
    if not synthetic:
        sources.extend(
            [
                ROOT / "docs/figure_manifest.json",
                ROOT / "docs/development_surface.json",
                ROOT / "docs/releases/retained-render/_build.md",
            ]
        )
    for path in (
        *sources,
        *figures,
        base / "config.yaml",
        base / "references.bib",
        base / "preamble.md",
        base / "README.md",
        ROOT / "docs/verification_metrics.json",
        ROOT / "output/figures/noise_metrics.json",
        ROOT / "output/figures/cover_visual.png",
    ):
        target = root / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    return root / "docs/manuscript"


def _failures(checks: list[dict[str, object]]) -> dict[str, str]:
    return {str(c["check"]): str(c["detail"]) for c in checks if c["status"] == "fail"}


def test_public_regeneration_matches_the_tracked_bytes_and_is_read_only_by_default(
    tmp_path: Path,
) -> None:
    base = _copy_inputs(tmp_path)
    args = ["--root", str(tmp_path)]
    staged = tmp_path / "preview"
    assert standard.main([*args, "--write-resolved", "--output-dir", str(staged)]) == 0
    assert not (base / "resolved").exists()
    assert standard.main([*args, "--write-resolved"]) == 0
    assert standard.main([*args, "--validate-only"]) == 0
    empirical = (base / "resolved/03ez_empirical_pilot.md").read_text(encoding="utf-8")
    published = standard.published_reader.load_published_reader(tmp_path, base)
    assert all(value in empirical for value in published.values())
    names = _manuscript_files(_read("docs/manuscript/config.yaml"))
    assert sorted(p.name for p in staged.iterdir()) == [Path(name).name for name in names]
    for name in names:
        tracked = ROOT / "docs/manuscript" / name
        assert (
            tracked.read_bytes()
            == (base / name).read_bytes()
            == (staged / tracked.name).read_bytes()
        )

    page = base / "resolved/00_abstract.md"
    authored = base / page.name
    assert PLACEHOLDER.search(authored.read_text(encoding="utf-8"))
    shutil.copyfile(authored, page)
    failures = _failures(standard.validate(tmp_path))
    assert set(failures) == {"manuscript.placeholders", "manuscript.resolved"}
    assert page.read_bytes() == authored.read_bytes()
    assert standard.main([*args, "--formats", "md,html"]) == 2
    assert not (tmp_path / "output/manuscript").exists()
    standard.write_resolved(tmp_path)
    page.write_bytes(page.read_bytes() + b"\n")
    assert set(_failures(standard.validate(tmp_path))) == {"manuscript.resolved"}
    page.unlink()
    assert "manuscript.files.exist" in _failures(standard.validate(tmp_path))
    standard.write_resolved(tmp_path)
    assert standard.main([*args, "--formats", "md,html"]) == 0
    assert standard.main([*args, "--check"]) == 0


def test_invalid_order_or_escaping_link_cannot_replace_a_public_page(tmp_path: Path) -> None:
    base = _copy_inputs(tmp_path)
    destination = standard.write_resolved(tmp_path)
    page = destination / "03_graphical_abstract.md"
    before = page.read_bytes()
    config = base / "config.yaml"
    original = config.read_text(encoding="utf-8")
    config.write_text(original.replace("resolved/00_abstract.md", "resolved/01_introduction.md"))
    assert "manuscript.files" in _failures(standard.validate(tmp_path))
    config.write_text(original.replace("cover_visual.png", "noise_metrics.json"))
    assert "registered image" in _failures(standard.validate(tmp_path))["manuscript.reader"]
    config.write_text(original)
    authored = base / page.name
    text = authored.read_text(encoding="utf-8")
    authored.write_text(text.replace(IMAGE_LINK.findall(text)[0], "README.md"), encoding="utf-8")
    with pytest.raises(ValueError, match="missing or invalid figure"):
        standard.write_resolved(tmp_path)
    assert page.read_bytes() == before
    with pytest.raises(FileExistsError):
        standard.write_resolved(ROOT, base)


@pytest.mark.parametrize(
    "relative",
    [
        "output/figures/noise_power.png",
        "output/figures/cover_visual.png",
        "output/figures/empirical_pilot_summary.png",
        "output/figures/graphical_abstract.png",
        "output/figures/noise_metrics.json",
        "docs/verification_metrics.json",
        "docs/releases/retained-render/_build.md",
    ],
)
def test_public_inputs_must_exist_and_match_their_pins(tmp_path: Path, relative: str) -> None:
    base = _copy_inputs(tmp_path)
    changed = tmp_path / relative
    if changed.name == "noise_power.png":
        changed.unlink()
    else:
        changed.write_bytes(changed.read_bytes() + b"\n")
    assert changed.name in _failures(standard.validate(tmp_path))["manuscript.reader"]
    assert standard.main(["--root", str(tmp_path), "--write-resolved"]) == 2
    assert not (base / "resolved").exists()


def test_render_rebases_all_images_and_binds_the_outputs(tmp_path: Path) -> None:
    pytest.importorskip("yaml")
    out = tmp_path / "nested" / "custom reader"
    standard.render(ROOT, out)
    combined = (out / "_combined_manuscript.md").read_text(encoding="utf-8")
    html = (out / "manuscript.html").read_text(encoding="utf-8")
    links = IMAGE_LINK.findall(combined)
    assert links == re.findall(r'<img src="([^"]+)"', html)
    assert "noise_power.png" in {Path(link).name for link in links}
    manifest_path = out / "render_manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    inputs = manifest["reader_inputs"]
    for link in links:
        asset = (out / unquote(link)).resolve(strict=True)
        assert asset.parent == ROOT / "output/figures"
        assert (
            inputs[asset.relative_to(ROOT).as_posix()]
            == hashlib.sha256(asset.read_bytes()).hexdigest()
        )
    assert not _failures(standard.check(ROOT, out))

    outputs = manifest.pop("outputs")
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    assert "manuscript.render.outputs" in _failures(standard.check(ROOT, out))
    manifest["outputs"] = outputs
    for bad in (
        None,
        [],
        {},
        {"manuscript.html": outputs["manuscript.html"]},
        {"_combined_manuscript.md": outputs["_combined_manuscript.md"]},
        {**outputs, "../other": "bogus"},
    ):
        manifest_path.write_text(json.dumps({**manifest, "outputs": bad}), encoding="utf-8")
        assert "manuscript.render.outputs" in _failures(standard.check(ROOT, out))
    manifest_path.write_text(json.dumps({**manifest, "reader_inputs": {}}), encoding="utf-8")
    assert "manuscript.render.sources" in _failures(standard.check(ROOT, out))

    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    (out / "manuscript.html").unlink()
    assert "manuscript.render.outputs" in _failures(standard.check(ROOT, out))
    (out / "manuscript.html").write_bytes(b"modified")
    outputs["manuscript.html"] = hashlib.sha256(b"modified").hexdigest()
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    assert "manuscript.render.outputs" in _failures(standard.check(ROOT, out))
    standard.render(ROOT, out, formats=("md",))
    assert not _failures(standard.check(ROOT, out))


@pytest.mark.parametrize("published", [False, True])
def test_template_preparation_uses_its_own_sections(tmp_path: Path, published: bool) -> None:
    pytest.importorskip("matplotlib")
    yaml = pytest.importorskip("yaml")
    from scripts import z_generate_manuscript_variables as prepare

    base = _copy_inputs(tmp_path, synthetic=not published)
    args = ["--published-reader"] if published else []
    assert prepare.main(args, root=tmp_path) == 0
    assert not (base / "resolved").exists()
    output = tmp_path / "output/manuscript"
    copied = (output / "config.yaml").read_text(encoding="utf-8")
    assert copied.startswith("# Project-resolved config\n")
    config = yaml.safe_load((base / "config.yaml").read_text(encoding="utf-8"))
    names = [Path(name).name for name in config["files"]]
    assert yaml.safe_load(copied) == {**config, "files": names}
    text = "\n".join((output / name).read_text(encoding="utf-8") for name in names)
    assert not PLACEHOLDER.search(text)
    figures = [(output / target).resolve(strict=True) for target in IMAGE_LINK.findall(text)]
    assert all(image.parent == (tmp_path / "output/figures").resolve() for image in figures)
    receipt = tmp_path / "output/data/published_reader_receipt.json"
    assert receipt.exists() == published
    if published:
        assert "withheld in this review" not in text
        assert "-withheld.png" not in text
        assert set(prepare.FIGURES) <= {path.name for path in figures}
        values = prepare.load_published_reader(tmp_path, base)
        assert all(value in text for value in values.values())
        standard.write_resolved(tmp_path)
        with pytest.raises(ValueError, match="separate --output-dir"):
            standard.render(tmp_path)
    else:
        assert not (tmp_path / prepare.READER).exists()
        assert "withheld in this review" in text
        assert prepare.REVIEW_NOTE in text
        assert {p.name for p in figures if p.name.endswith("-withheld.png")} == {
            f"{Path(name).stem}-withheld.png" for name in prepare.FIGURES
        }
        assert all(not (tmp_path / "output/figures" / name).exists() for name in prepare.FIGURES)
