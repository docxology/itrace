#!/usr/bin/env python3
"""Validate and deterministically render docs/manuscript/ offline (Markdown + HTML)."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sys
from dataclasses import dataclass
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType
from typing import Any


def _source_module(name: str) -> ModuleType:
    # The compliance job installs only PyYAML and pytest. Load the two stdlib-only
    # helpers from this checkout without importing the numerical package initializer.
    path = Path(__file__).resolve().parents[1] / "src" / "itrace" / f"{name}.py"
    spec = spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load {path}")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


manuscript = _source_module("manuscript")
published_reader = _source_module("published_reader")

MANUSCRIPT_DIR = Path("docs/manuscript")
DEFAULT_OUTPUT_DIR = Path("output/manuscript")
_PDF_SKIPPED = "pdf (offline renderer writes Markdown and HTML)"


@dataclass(frozen=True)
class _Reader:
    title: str
    version: str
    sections: dict[str, str]
    inputs: dict[str, str]


def _check(name: str, ok: bool, detail: str) -> dict[str, object]:
    return {"check": name, "status": "pass" if ok else "fail", "detail": detail}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _inspect(root: Path, *, compare: bool = True) -> tuple[list[dict[str, object]], _Reader | None]:
    import yaml

    root = root.resolve()
    base = root / MANUSCRIPT_DIR
    checks: list[dict[str, object]] = []
    checks.append(
        _check("manuscript.dir", base.is_dir() and base.resolve() == base, str(MANUSCRIPT_DIR))
    )
    checks.append(
        _check(
            "manuscript.config",
            (base / "config.yaml").is_file(),
            str(MANUSCRIPT_DIR / "config.yaml"),
        )
    )
    checks.append(
        _check(
            "manuscript.readme",
            (base / "README.md").is_file(),
            str(MANUSCRIPT_DIR / "README.md"),
        )
    )
    bib = base / "references.bib"
    checks.append(
        _check(
            "manuscript.references",
            bib.is_file() and bib.stat().st_size > 0,
            str(MANUSCRIPT_DIR / "references.bib"),
        )
    )
    config_path = base / "config.yaml"
    if not config_path.is_file() or base.resolve() != base:
        return checks, None
    try:
        config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
        if not isinstance(config, dict):
            raise TypeError("config.yaml must contain a mapping")
    except (OSError, ValueError, TypeError, yaml.YAMLError) as error:
        checks.append(
            _check("manuscript.config.parse", False, f"cannot parse config.yaml: {error}")
        )
        return checks, None
    config_typed: dict[str, Any] = config
    raw_paper = config_typed.get("paper")
    paper: dict[str, Any] = raw_paper if isinstance(raw_paper, dict) else {}
    checks.append(
        _check(
            "manuscript.title",
            isinstance(paper.get("title"), str) and bool(paper.get("title", "").strip()),
            repr(paper.get("title")),
        )
    )
    checks.append(
        _check(
            "manuscript.version",
            isinstance(paper.get("version"), str) and bool(str(paper.get("version", "")).strip()),
            repr(paper.get("version")),
        )
    )
    authors = config_typed.get("authors")
    authors_ok = (
        isinstance(authors, list)
        and len(authors) > 0
        and all(
            isinstance(a, dict) and (a.get("name") or a.get("family-names") or a.get("family"))
            for a in authors
        )
    )
    checks.append(
        _check(
            "manuscript.authors",
            authors_ok,
            f"{len(authors) if isinstance(authors, list) else 0} author(s)",
        )
    )
    try:
        sources = manuscript._configured_sources(base, config.get("files"))
    except (OSError, ValueError) as error:
        checks.append(_check("manuscript.files", False, str(error)))
        return checks, None
    checks.append(_check("manuscript.files", True, f"{len(sources)} sections"))
    if any(item["status"] == "fail" for item in checks):
        return checks, None
    try:
        cover = paper["cover"]["image"]
        if not isinstance(cover, str) or Path(cover).is_absolute():
            raise ValueError("paper.cover.image must name a project figure")
        published = published_reader.load_published_reader(root, base)
        sections, inputs = manuscript._public_sections(root, sources, published, cover)
        inputs[published_reader.READER] = published_reader.READER_SHA256
        reader = _Reader(paper["title"], paper["version"], sections, inputs)
        checks.append(_check("manuscript.reader", True, "verified public inputs and figures"))
        if compare:
            checks.extend(_compare_resolved(base, reader))
    except (OSError, KeyError, TypeError, ValueError, RuntimeError) as error:
        checks.append(_check("manuscript.reader", False, str(error)))
        return checks, None
    return checks, reader


def _compare_resolved(base: Path, reader: _Reader) -> list[dict[str, object]]:
    """Scan the raw files just like the external audit, then check every byte."""
    missing: list[str] = []
    placeholders: list[str] = []
    stale: list[str] = []
    for name, expected in reader.sections.items():
        path = base / name
        if path.resolve() != path or not path.is_file() or not path.stat().st_size:
            missing.append(name)
            continue
        raw = path.read_bytes()
        if manuscript._PLACEHOLDER.search(raw.decode("utf-8", errors="replace")):
            placeholders.append(name)
        if raw != expected.encode("utf-8"):
            stale.append(name)
    return [
        _check("manuscript.files.exist", not missing, ", ".join(missing) or "all present"),
        _check("manuscript.placeholders", not placeholders, ", ".join(placeholders) or "none"),
        _check(
            "manuscript.resolved",
            not stale,
            "refresh with --write-resolved: " + ", ".join(stale) if stale else "all current",
        ),
    ]


def validate(root: Path) -> list[dict[str, object]]:
    return _inspect(root)[0]


def _require_reader(root: Path, *, compare: bool = True) -> _Reader:
    checks, reader = _inspect(root, compare=compare)
    failures = [f"{item['check']}: {item['detail']}" for item in checks if item["status"] == "fail"]
    if failures or reader is None:
        raise ValueError("; ".join(failures))
    return reader


def write_resolved(root: Path, output_dir: Path | None = None) -> Path:
    """Regenerate all listed pages, optionally staging identical bytes in a new directory."""
    root = root.resolve()
    reader = _require_reader(root, compare=False)
    destination = root / MANUSCRIPT_DIR / "resolved" if output_dir is None else output_dir.resolve()
    if destination.resolve() != destination or (output_dir is not None and output_dir.is_symlink()):
        raise ValueError("Refusing a redirected resolved directory")
    destination.mkdir(parents=True, exist_ok=output_dir is None)
    pages = {Path(name).name: text.encode("utf-8") for name, text in reader.sections.items()}
    _write_documents(destination, pages)
    return destination


def _write_documents(destination: Path, documents: dict[str, bytes]) -> None:
    """Stage every change first. Replace individual files without following old links."""
    with TemporaryDirectory(dir=destination, prefix=".prepare-") as scratch:
        replacements = []
        for name, raw in documents.items():
            path = destination / name
            if path.is_symlink() or (path.exists() and not path.is_file()):
                raise ValueError(f"Refusing to replace {path}")
            if path.is_file() and path.read_bytes() == raw:
                continue
            staged = Path(scratch) / path.name
            staged.write_bytes(raw)
            replacements.append((staged, path))
        for staged, path in replacements:
            staged.replace(path)


def _fallback_html(markdown: str, title: str) -> str:
    body: list[str] = []
    in_list = False
    for block in re.split(r"\n\s*\n", markdown.strip()):
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        image = manuscript._IMAGE.fullmatch(" ".join(lines))
        if image:
            if in_list:
                body.append("</ul>")
                in_list = False
            caption = html.escape(image[1])
            url = html.escape(image[2])
            body.append(
                f'<figure><img src="{url}" alt="{caption}">'
                f"<figcaption>{caption}</figcaption></figure>"
            )
            continue
        heading = re.match(r"^(#{1,6})\s+(.*)$", lines[0])
        if heading and len(lines) == 1:
            if in_list:
                body.append("</ul>")
                in_list = False
            level = len(heading.group(1))
            body.append(f"<h{level}>{html.escape(heading.group(2))}</h{level}>")
            continue
        if all(line.startswith(("- ", "* ")) for line in lines):
            if not in_list:
                body.append("<ul>")
                in_list = True
            for line in lines:
                body.append(f"<li>{html.escape(line[2:])}</li>")
            continue
        if in_list:
            body.append("</ul>")
            in_list = False
        body.append("<p>" + html.escape(" ".join(lines)) + "</p>")
    if in_list:
        body.append("</ul>")
    return (
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        f"<title>{html.escape(title)}</title>\n"
        "<style>body{max-width:52rem;margin:2rem auto;padding:0 1.25rem;"
        "font:16px/1.55 system-ui,sans-serif;}"
        "img{max-width:100%;height:auto}"
        "code,pre{font-family:ui-monospace,monospace;}</style>\n"
        "</head>\n<body>\n" + "\n".join(body) + "\n</body>\n</html>\n"
    )


def _render_plan(
    root: Path, out: Path, reader: _Reader, formats: tuple[str, ...]
) -> tuple[dict[str, object], dict[str, bytes]]:
    """Compute the same documents and digest inventory for render and read-only check."""
    if set(formats) - {"md", "html", "pdf"}:
        raise ValueError("Expected md, html or pdf")
    base = root / MANUSCRIPT_DIR
    pages = []
    for name, text in reader.sections.items():
        moved, _ = manuscript._move_images(text, root=root, source=base / name, destination=out)
        pages.append(moved.strip())
    combined = "\n\n".join(pages) + "\n"
    documents = {"_combined_manuscript.md": combined.encode("utf-8")}
    renderers = {"md": "builtin-concat"}
    if "html" in formats:
        documents["manuscript.html"] = _fallback_html(combined, reader.title).encode("utf-8")
        renderers["html"] = "builtin-html"
    manifest: dict[str, object] = {
        "schema": "docxology-manuscript-render/2",
        "title": reader.title,
        "version": reader.version,
        "sources": {name: _sha256(base / name) for name in reader.sections},
        "reader_inputs": reader.inputs,
        "bibliography": _sha256(base / "references.bib"),
        "config": _sha256(base / "config.yaml"),
        "outputs": {name: hashlib.sha256(data).hexdigest() for name, data in documents.items()},
        "formats": list(renderers),
        "renderers": renderers,
        "skipped": [_PDF_SKIPPED] if "pdf" in formats else [],
    }
    return manifest, documents


def render(
    root: Path,
    output_dir: Path | None = None,
    formats: tuple[str, ...] = ("md", "html"),
) -> dict[str, object]:
    root = root.resolve()
    reader = _require_reader(root)
    out = (output_dir or root / DEFAULT_OUTPUT_DIR).resolve()
    if any((out / Path(name).name).exists() for name in reader.sections):
        raise ValueError("Choose a separate --output-dir for the standard reader")
    manifest, documents = _render_plan(root, out, reader, formats)
    out.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    documents["render_manifest.json"] = serialized.encode("utf-8")
    _write_documents(out, documents)
    return manifest


def check(root: Path, output_dir: Path | None = None) -> list[dict[str, object]]:
    root = root.resolve()
    checks, reader = _inspect(root)
    if reader is None or any(item["status"] == "fail" for item in checks):
        return checks
    out = (output_dir or root / DEFAULT_OUTPUT_DIR).resolve()
    try:
        path = out / "render_manifest.json"
        if path.is_symlink():
            raise ValueError("Refusing a redirected render manifest")
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(manifest, dict) or manifest.get("formats") not in (
            ["md"],
            ["md", "html"],
        ):
            raise ValueError("Missing or invalid manuscript formats")
        formats = tuple(manifest["formats"])
        if manifest.get("skipped") == [_PDF_SKIPPED]:
            formats += ("pdf",)
        expected, documents = _render_plan(root, out, reader, formats)
        matches = all(
            manifest.get(key) == value for key, value in expected.items() if key != "outputs"
        )
        checks.append(
            _check(
                "manuscript.render.sources",
                matches,
                "inputs match manifest" if matches else "inputs or format metadata changed",
            )
        )
        # Never read paths from the manifest. Require a complete map and the
        # deterministic bytes of every promised format, including Markdown.
        bad = [
            name
            for name, data in documents.items()
            if (out / name).is_symlink()
            or not (out / name).is_file()
            or (out / name).read_bytes() != data
        ]
        complete = manifest.get("outputs") == expected["outputs"]
        checks.append(
            _check(
                "manuscript.render.outputs",
                complete and not bad,
                ", ".join(bad) or ("outputs match" if complete else "invalid output digests"),
            )
        )
    except (OSError, ValueError) as error:
        checks.append(_check("manuscript.render.manifest", False, str(error)))
    return checks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--formats", default="md,html")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--validate-only", action="store_true")
    mode.add_argument(
        "--write-resolved",
        action="store_true",
        help="Refresh docs/manuscript/resolved, or stage its bytes in a new --output-dir",
    )
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if args.validate_only or args.check:
        checks = validate(root) if args.validate_only else check(root, args.output_dir)
        failed = 0
        for item in checks:
            ok = item["status"] == "pass"
            failed += 0 if ok else 1
            print(f"[{'PASS' if ok else 'FAIL'}] {item['check']}: {item['detail']}")
        return 1 if failed else 0
    formats = tuple(item.strip() for item in args.formats.split(",") if item.strip())
    try:
        if args.write_resolved:
            print(f"Prepared public pages in {write_resolved(root, args.output_dir)}")
            return 0
        manifest = render(root, args.output_dir, formats=formats)
    except (OSError, ValueError, RuntimeError) as error:
        print(f"manuscript render failed: {error}", file=sys.stderr)
        return 2
    print(f"rendered {manifest['title']} v{manifest['version']} -> {manifest['formats']}")
    rendered_outputs = manifest["outputs"]
    if isinstance(rendered_outputs, dict):
        for name, digest in sorted(rendered_outputs.items()):
            print(f"  {name}: {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
