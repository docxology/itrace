from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from pathlib import Path

from itrace.version import CONCEPT_DOI, PUBLISHED_VERSION, RELEASE_DATE, VERSION_DOI, __version__

# Published identities are independent of the current package version.
_MANUSCRIPT_DOI = "10.5281/zenodo.23419306"
# These exact files include the manuscript correction made after the software tag.
_PUBLISHED_SHA256 = {
    ".zenodo.json": "74c8cdfc1857ad3cd68a14ebc944fc01779862a55e9e34a43b9ba4ef1295e777",
    "CITATION.cff": "01b348732a5f2101e73bb6f89dcdaab8a6c3c3b267c70bbf2895668843861b6c",
    "codemeta.json": "a126c50487601eb60c3517a2bee02092a1473ddc2ac8fe250e7d827f13f6518d",
}


def _fields(text: str) -> dict[str, str]:
    """Read one canonical mapping level, keeping child blocks separate from scalars.

    The core audit has no YAML dependency. Require plain keys, two-space child
    indentation and one-line scalar values. Reject alternate spellings and
    duplicates instead of silently overlooking conflicting metadata.
    """
    values: dict[str, str] = {}
    block = ""
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if block and line.startswith("  "):
            values[block] += line[2:] + "\n"
            continue
        match = re.fullmatch(r"([a-z][a-z0-9_-]*):(?: (\S.*))?", line)
        if not match or match[1] in values:
            raise ValueError("expected unique plain keys and canonical indentation")
        key, value = match.groups()
        block = key if value is None else ""
        values[key] = value or ""
    return values


def _check_citation(text: str) -> None:
    fields = _fields(text)
    if fields["version"] != json.dumps(__version__):
        raise ValueError("citation version differs from package version")
    if __version__ != PUBLISHED_VERSION and {"date-released", "doi", "identifiers"} & fields.keys():
        raise ValueError("planned software cannot claim a release date or DOI")

    # Compare reference roles as well as identifiers. Swapping two valid DOIs is invalid.
    references = fields["references"]
    if not references.startswith("- "):
        raise ValueError("expected a list of software and manuscript references")
    software, manuscript = (
        _fields(entry.replace("\n  ", "\n")) for entry in references[2:].split("\n- ")
    )
    if (
        software["type"] != "software"
        or software["version"] != json.dumps(PUBLISHED_VERSION)
        or software["doi"] != json.dumps(VERSION_DOI)
        or manuscript["type"] != "generic"
        or manuscript["doi"] != json.dumps(_MANUSCRIPT_DOI)
    ):
        raise ValueError("published references differ")


def _check_manuscript(text: str) -> None:
    fields = _fields(text)
    paper = _fields(fields["paper"])
    publication = _fields(fields["publication"])
    published = date.fromisoformat(RELEASE_DATE)
    cover_date = f"{published:%B} {published.day}, {published.year}"
    if paper["version"] != json.dumps(__version__) or paper["date"] != json.dumps(cover_date):
        raise ValueError("paper version or historical cover date differs")
    if (
        publication["intended_version"] != json.dumps(__version__)
        or publication["last_published_version"] != json.dumps(PUBLISHED_VERSION)
        or publication["release_status"] != '"unreleased"'
        or publication.keys()
        - {
            "intended_version",
            "last_published_version",
            "release_status",
            "repository_label",
            "repository_url",
        }
    ):
        raise ValueError("planned publication details differ")


def release_issues(root: Path) -> list[str]:
    root = root.resolve()
    issues: list[str] = []
    archived = f"docs/releases/v{PUBLISHED_VERSION}"
    metadata_paths = (
        f"{archived}/.zenodo.json",
        f"{archived}/codemeta.json",
        "docs/verification_metrics.json",
        "docs/figure_manifest.json",
        "docs/TRACEABILITY_MATRIX.json",
    )
    payloads = {name: json.loads((root / name).read_text()) for name in metadata_paths}
    for name, payload in payloads.items():
        if payload.get("version") != PUBLISHED_VERSION:
            issues.append(f"{name}: version differs from {PUBLISHED_VERSION}")
    for filename, expected in _PUBLISHED_SHA256.items():
        source = root / archived / filename
        if source.is_symlink() or hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            issues.append(f"{archived}/{filename}: archived bytes differ")
    for name, check in (
        ("CITATION.cff", _check_citation),
        ("docs/manuscript/config.yaml", _check_manuscript),
    ):
        try:
            check((root / name).read_text(encoding="utf-8"))
        except (ValueError, KeyError) as exc:
            issues.append(f"{name}: {exc}")
    required = {
        "pyproject.toml": (f'version = "{__version__}"',),
        "uv.lock": (f'name = "itrace"\nversion = "{__version__}"',),
        f"{archived}/CITATION.cff": (
            f'version: "{PUBLISHED_VERSION}"',
            f'date-released: "{RELEASE_DATE}"',
            f'doi: "{VERSION_DOI}"',
            CONCEPT_DOI,
        ),
        "README.md": (VERSION_DOI, CONCEPT_DOI),
        "docs/manuscript/00_abstract.md": (VERSION_DOI, CONCEPT_DOI),
        "docs/releases/retained-render/_build.md": (VERSION_DOI, CONCEPT_DOI),
        f"{archived}.md": (f"iTrace v{PUBLISHED_VERSION}", VERSION_DOI, CONCEPT_DOI),
    }
    for name, values in required.items():
        text = (root / name).read_text()
        for value in values:
            if value not in text:
                issues.append(f"{name}: missing {value!r}")
    for name in ("codemeta.json", ".zenodo.json"):
        current = json.loads((root / name).read_text())
        if current.get("version") != __version__:
            issues.append(f"{name}: development version differs from {__version__}")
        if __version__ != PUBLISHED_VERSION and any(
            key in current for key in ("publication_date", "doi", "datePublished")
        ):
            issues.append(f"{name}: planned software cannot claim a release date or DOI")
        if name == ".zenodo.json" and (
            current.get("license") != "mit" or current.get("access_right") != "open"
        ):
            issues.append(".zenodo.json: expected open MIT software")
        if name == ".zenodo.json":
            documented = [
                item.get("identifier")
                for item in current.get("related_identifiers", [])
                if isinstance(item, dict)
                and item.get("scheme") == "doi"
                and item.get("relation") == "isDocumentedBy"
            ]
            if documented != [_MANUSCRIPT_DOI]:
                issues.append(".zenodo.json: corrected manuscript DOI differs")
    zenodo = payloads[f"{archived}/.zenodo.json"]
    if zenodo.get("publication_date") != RELEASE_DATE:
        issues.append(f"{archived}/.zenodo.json: publication date differs")
    if zenodo.get("license") != "mit" or zenodo.get("access_right") != "open":
        issues.append(f"{archived}/.zenodo.json: expected open MIT software")
    metrics = payloads["docs/verification_metrics.json"]
    for key, value in (("doi_version", VERSION_DOI), ("doi_concept", CONCEPT_DOI)):
        if metrics.get(key) != value:
            issues.append(f"docs/verification_metrics.json: {key} differs")
    figures = payloads["docs/figure_manifest.json"].get("figures", [])
    if not figures:
        issues.append("docs/figure_manifest.json: empty artifact inventory")
    seen: set[Path] = set()
    for item in figures:
        path = (root / item["path"]).resolve()
        if not path.is_relative_to(root) or path in seen:
            issues.append(f"figure path escapes repository or is duplicated: {item['path']}")
            continue
        seen.add(path)
        content = path.read_bytes()
        if len(content) != item["bytes"] or hashlib.sha256(content).hexdigest() != item["sha256"]:
            issues.append(f"figure integrity differs: {item['path']}")
    if not (root / "docs/releases/retained-render/_build.pdf").read_bytes().startswith(b"%PDF-"):
        issues.append("docs/releases/retained-render/_build.pdf: invalid PDF header")
    return issues


def write_asset_manifest(directory: Path, commit: str) -> Path:
    if re.fullmatch(r"[0-9a-f]{40}", commit) is None:
        raise ValueError("commit must be an exact 40-character Git SHA")
    manifest = directory / "release-manifest.json"
    checksums = directory / "SHA256SUMS"
    if manifest.exists() or checksums.exists():
        raise FileExistsError(
            "release inventory already exists; preserve it and use a new directory"
        )
    paths = sorted(directory.iterdir())
    if not paths:
        raise ValueError("release payload is empty")
    for path in paths:
        if (
            path.is_symlink()
            or not path.is_file()
            or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", path.name) is None
        ):
            raise ValueError(
                f"release assets must be regular files with portable names: {path.name}"
            )
    files = []
    for path in paths:
        content = path.read_bytes()
        if not content:
            raise ValueError(f"release asset is empty: {path.name}")
        files.append(
            {
                "name": path.name,
                "bytes": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
            }
        )
    with checksums.open("x") as stream:
        stream.writelines(f"{item['sha256']}  {item['name']}\n" for item in files)
    content = checksums.read_bytes()
    files.append(
        {
            "name": checksums.name,
            "bytes": len(content),
            "sha256": hashlib.sha256(content).hexdigest(),
        }
    )
    with manifest.open("x") as stream:
        json.dump(
            {
                "version": __version__,
                "commit": commit,
                "doi": VERSION_DOI if __version__ == PUBLISHED_VERSION else None,
                "files": files,
            },
            stream,
            indent=2,
        )
        stream.write("\n")
    return manifest
