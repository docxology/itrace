"""Check that relative Markdown links in repository documentation resolve."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
SKIP_PREFIXES = ("http://", "https://", "mailto:", "#")
SKIP_PARTS = ("node_modules", ".venv", "output/", "target/")


def _documentation_files() -> list[Path]:
    files = [ROOT / "README.md", ROOT / "STANDALONE.md", ROOT / "CHANGELOG.md"]
    files += sorted((ROOT / "docs").rglob("*.md"))
    return [p for p in files if p.is_file()]


def test_relative_markdown_links_resolve() -> None:
    broken: list[str] = []
    for doc in _documentation_files():
        for match in LINK.finditer(doc.read_text(encoding="utf-8", errors="replace")):
            raw = match.group(1).strip().strip("<>")
            target = raw.split()[0] if raw else raw
            if not target or target.startswith(SKIP_PREFIXES):
                continue
            target = target.split("#", 1)[0]
            paper_figure = doc.is_relative_to(ROOT / "docs/manuscript") and match[0].startswith("!")
            if not target or (not paper_figure and any(part in target for part in SKIP_PARTS)):
                continue
            resolved = (doc.parent / target).resolve()
            if not resolved.exists():
                broken.append(f"{doc.relative_to(ROOT)} -> {raw}")
    assert not broken, "broken relative documentation links: " + "; ".join(broken)
