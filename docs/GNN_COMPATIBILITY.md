# Running GNN alongside iTrace

iTrace acquires and analyzes derived gaze records. It does not import GNN or
render generative models. Keep a GNN installation separate from a webcam study
environment; adding GNN to that environment does not connect it to the study.

## Dependency boundary

The [GNN v5.2.1 package](https://github.com/ActiveInferenceInstitute/Generalized_Notation_Notation/blob/v5.2.1/pyproject.toml)
declares NumPy 2 or later. The current iTrace [lockfile](../uv.lock) resolves
MediaPipe 1.2.3 with NumPy 2.4.6 or 2.5.5, depending on the interpreter.
The older MediaPipe 0.10.21 NumPy constraint applies to earlier iTrace
installations. The current declarations describe each project's own resolved
environment. A combined installation and capture run would need their own
verification.

Use each repository's committed lockfile and its own environment. Keep the
runtime and base interpreter on the intended storage volume, and bind
`UV_PROJECT_ENVIRONMENT`, `UV_PYTHON`, caches and temporary directories explicitly.
Check GNN's `uv.toml` for the exact uv version to use.

For GNN, compare both package and source versions in its selected environment:

```bash
uv run --locked --no-sync python -c \
  'import gnn, importlib.metadata as m; print(gnn.__version__); print(m.version("generalized-notation-notation")); print(gnn.__file__)'
uv run --locked --no-sync gnn --help
```

An editable checkout can expose current source while retaining old distribution
metadata. Refresh its locked installation and verify both values before using
it. Keep an environment owned by a live process unchanged; create a separate
environment for the refresh. Consult the [GNN version map](https://github.com/ActiveInferenceInstitute/Generalized_Notation_Notation/blob/main/docs/VERSION_MAP.md)
and [published releases](https://github.com/ActiveInferenceInstitute/Generalized_Notation_Notation/releases)
for current software and release identities.

## Study and model evidence

Treat any later model integration as a separate, versioned analysis boundary.
Bind the GNN revision, model bytes and parser/extractor identity, as well as the
iTrace session manifest, captured records and declared observation mapping.
Do not resume scored collection, rewrite old provenance or treat a synthetic
model execution as participant behavior. Parsing a model does not establish that
it describes a recorded session or that its predictions fit the participant.

For collection, follow the [self-experiment run guide](RUN_SELF_EXPERIMENT.md).
For software verification and installed-package checks, follow
[development and verification](DEVELOPMENT.md).
