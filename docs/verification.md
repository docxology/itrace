# Verification — itrace

These commands run from a clean checkout and prove the repository-standard and
repository-specific surfaces without network access (install the stack
dependencies first as described in the README or `docs/guides/getting-started.md`).

## Commands and what they prove

```bash
uv run --locked --with pytest --with pytest-timeout --with tomli pytest tests/ -q
python scripts/check_versioning.py --root .
python scripts/standard_manuscript.py --root . --validate-only
python scripts/build_api_docs.py --check
python -m pytest --noconftest tests/test_repository_standard.py -q
```

| Surface | Verified by |
| --- | --- |
| Repository tests | `uv run --locked --with pytest --with pytest-timeout --with tomli pytest tests/ -q` |
| uv run --locked --extra dev python scripts/verify.py --out-dir output/verification/ci | Additional repository gate (see `docs/guides/testing.md`) |
| Versioning | `python scripts/check_versioning.py --root .` — version matches `pyproject.toml`, `CITATION.cff`, `CHANGELOG.md`, manuscript `paper.version`, and package/workspace manifests where present |
| Manuscript sources | `python scripts/standard_manuscript.py --root . --validate-only` checks the raw listed pages for placeholders and compares their bytes to a fresh build from the authored sources and verified public inputs, including the cover and section figures. |
| Rendered manuscript check (optional offline render) | `python scripts/standard_manuscript.py --root . --formats md,html` then `python scripts/standard_manuscript.py --root . --check` verifies the complete digest inventory and both documents against a fresh in-memory build. |
| API docs | `python scripts/build_api_docs.py --check` compares `docs/api/index.md` with generator output |
| Repository-standard tests | `python -m pytest --noconftest tests/test_repository_standard.py -q` — required files, docs layout, README surfaces, manuscript contract, version alignment, and CI workflow presence |
| External compliance audit | `python scripts/check_compliance.py --root <repo>` from `docxology/template_docxology_public` — all required checks of the docxology public-repository standard |

CI runs `uv run --locked --with pytest --with pytest-timeout --with tomli pytest tests/ -q` for each supported Python, plus `uv build --wheel`, the development verification gate, and the compliance job.

The compliance job uses PyYAML and pytest. The external audit runs separately.
See the [standard rendering guide](guides/manuscript-rendering.md) for page
regeneration and separate output directories for Template builds.

## Expected results

Version 0.5.0 is consistent across `pyproject.toml`, `src/itrace/version.py` (re-exported as `itrace.__version__`), `CITATION.cff`, `docs/manuscript/config.yaml`, and `CHANGELOG.md`. The manuscript validator reports all checks passing;
the repository-standard tests pass; the repository's own test suite passes as
recorded in its CI or local run. Do not hand-edit generated artifacts such as
`docs/api/index.md` or `output/manuscript/render_manifest.json`.
