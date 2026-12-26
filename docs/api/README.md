# API reference — itrace

`docs/api/index.md` is generated from the `itrace` package source under
`src/itrace/` by `scripts/build_api_docs.py --write` using the Python AST (no
imports required). Never hand-edit the generated index; verify freshness with:

```bash
python scripts/build_api_docs.py --check
```

The generator lists every module file, public top-level functions, classes,
and public methods with signatures and docstring summaries.

## Additional interfaces and references

- Entry points and scripts: scripts/verify.py, scripts/generate_figures.py, scripts/render_manuscript.py (template pipeline), scripts/z_generate_manuscript_variables.py
- Repository guides: docs/DESIGN.md, docs/DEVELOPMENT.md, docs/ISA.md, docs/manuscript/README.md
- Related documentation: [../documentation-index.md](../documentation-index.md) and [../manuscript/README.md](../manuscript/README.md)
