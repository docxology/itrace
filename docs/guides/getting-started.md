# Getting started — itrace

Python >= 3.12 and uv; `uv sync --locked --extra dev` installs the core plus development verification tools. The capture backend stays optional so the pure analysis core runs headlessly.

## Repository layout

- `docs/` — documentation, guides, manuscript, API notes, release notes
- `tests/` — test suite
- `.github/workflows/` — continuous integration
- stack manifest: `pyproject.toml`

## First checks

```bash
uv run --locked --with pytest --with pytest-timeout --with tomli pytest tests/ -q
python scripts/check_versioning.py --root .
python scripts/standard_manuscript.py --root . --validate-only
```

See [../verification.md](../verification.md) for what each command proves and
[../repository-standard.md](../repository-standard.md) for the standard.
