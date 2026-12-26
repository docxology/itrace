# Standalone guide

`itrace` is a `uv`-managed Python package (`src/itrace/`) with a synthetic offline review and a published-reader render.

```bash
uv sync --locked
uv run --locked pytest tests/ -q
uv run --locked python scripts/verify.py --out-dir output/verification/local
```

See [docs/README.md](docs/README.md), [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md), and [docs/manuscript/README.md](docs/manuscript/README.md).
