# Synthetic analysis and manuscript review

The pure NumPy/SciPy analysis runs with synthetic arrays. The capture and
dashboard extras are separate. Use Python 3.14 and the locked development
environment for the workflow below.

From a source checkout, run focused numerical and manuscript checks.

```bash
uv sync --locked --extra dev --python 3.14
uv run --no-sync --python 3.14 python -m pytest tests/test_geometry.py tests/test_detection.py tests/test_velocity.py tests/test_pupil.py tests/test_synthetic_session.py tests/test_scene.py tests/test_manuscript_audit.py tests/test_manuscript_render.py
```

For a minimal offline review checkout, materialize the source, manuscript and
figure inputs below. A blobless sparse clone can select
the root package configuration, `docs/`, `scripts/`, `src/`, `tests/`, and the
listed files under `output/figures/`. Exclude `data/`, capture outputs,
`docs/empirical_*.json`, `docs/manuscript/resolved/` and
`docs/releases/retained-render/`. Review preparation
reads the software metrics in `docs/verification_metrics.json`, the synthetic
noise ledger, and these synthetic figures.

- `closed_loop_summary.png`, `cover_visual.png`, `direction_polar.png`,
  `eye_orbs_still.png`, `graphical_abstract.png`, and `main_sequence.png`
- `noise_metrics.json`, `noise_power.png`, `resampling_sensitivity.png`,
  and `statistical_diagnostics.png`

The review generator labels historical participant-derived tokens and four
figure panels as withheld. The full authored sources and the
[published manuscript](https://doi.org/10.5281/zenodo.23419306) retain the
original paper. The review uses the recorded software and synthetic metrics.
Its PDF and HTML are separate from the published edition.

Use a clean, isolated project checkout with the locked environment above and
[docxology/template at the pinned
revision](https://github.com/docxology/template/tree/87704feae0a4490ef7dad9c931d268e8c30273c2).
Install the Template environment and put Pandoc, a matching pandoc-crossref,
XeLaTeX and BibTeX on PATH. Start from the iTrace checkout, whose physical
directory must be named `itrace`. Use an unused Template `projects/working/itrace`
slot.

```bash
(
  set -eu
  PROJECT_ROOT="$(pwd -P)"
  TEMPLATE_ROOT=/path/to/template
  test "$(git -C "$TEMPLATE_ROOT" rev-parse HEAD)" = 87704feae0a4490ef7dad9c931d268e8c30273c2
  uv run --no-sync --python 3.14 python scripts/z_generate_manuscript_variables.py
  cd "$TEMPLATE_ROOT"
  mkdir -p projects/working
  ln -s "$PROJECT_ROOT" projects/working/itrace
  uv run --no-sync --python 3.14 python scripts/pipeline/stage_03_render.py --project working/itrace --skip-manuscript-hydration
  uv run --no-sync --python 3.14 python scripts/pipeline/stage_04_validate.py --project working/itrace
)
```

The hydration script reads the authored templates and writes individual
sections and a matching config in `output/manuscript/`. Use a fresh output
tree for each Template mode. Keep the [standard reader](guides/manuscript-rendering.md)
in a separate output directory. Stage 03
uses those prepared inputs to build `output/pdf/itrace_combined.pdf` and
`output/web/index.html` in the project checkout. Stage 04 writes the validation
and rendered provenance receipts under `output/reports/`. Check that the intended
sections, bibliography and figures are present and the review's withheld
evidence is clearly marked.

The PDF embeds its equations. The default HTML displays typeset equations when
the browser can reach Template's pinned MathJax CDN.
