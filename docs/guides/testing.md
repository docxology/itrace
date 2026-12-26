# Testing — itrace

## Main test command

```bash
uv run --locked --with pytest --with pytest-timeout --with tomli pytest tests/ -q
```

CI runs `uv run --locked --with pytest --with pytest-timeout --with tomli pytest tests/ -q` for each supported Python, plus `uv build --wheel`, the development verification gate, and the compliance job.

## Additional repository gates

```bash
uv run --locked --extra dev python scripts/verify.py --out-dir output/verification/ci
```


## Repository-standard test

`tests/test_repository_standard.py` reads real tracked files and verifies the
required standard surfaces, manuscript section contract (no unresolved
placeholders), version consistency across manifests/citation/changelog, and
README/CI/docs presence. Run it with:

```bash
python -m pytest --noconftest tests/test_repository_standard.py -q
```

CI in `.github/workflows/` invokes this test in a `compliance` job alongside
version, manuscript, and API-doc checks.
