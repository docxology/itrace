# Manuscript rendering — itrace

Section sources use template `{{TOKEN}}` markers resolved from `docs/verification_metrics.json` and figure/metric data by `scripts/z_generate_manuscript_variables.py`; `config.yaml` lists the token-free hydrated sections under `docs/manuscript/resolved/` for the standard renderer.

## Commands

```bash
python scripts/standard_manuscript.py --root . --validate-only
python scripts/standard_manuscript.py --root . --formats md,html
python scripts/standard_manuscript.py --root . --check
```

- `--validate-only` checks `config.yaml` metadata, the non-empty ordered
  `files` list, and that every listed section exists inside
  `docs/manuscript/` with no `{{token}}` or `<<TOKEN>>` placeholders.
- Rendering writes `output/manuscript/_combined_manuscript.md`,
  `output/manuscript/manuscript.html`, and a deterministic
  `output/manuscript/render_manifest.json` with SHA-256 digests. The output
  directory is regenerable and normally ignored by git.
- `--check` fails when sources or rendered outputs differ from the manifest.
