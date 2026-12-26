# Developer guides

## Run the analysis core

From the repository root, use a dedicated environment with the locked core
dependencies. This example uses Python 3.14, as in the synthetic review.

```sh
uv sync --locked --python 3.14
uv run --no-sync --python 3.14 itrace demo --direction 90
```

The demo generates gaze and pupil arrays in memory. It prints sample and event
counts, a recovered bearing for the upward saccade, and a pupil summary. For
file-based checks, the [CSV I/O module](../../src/itrace/io.py) defines the
optional `y_axis` and pupil `unit` columns consumed by `itrace analyze`.

## Choose the development environment

| Task | Dependency choice |
| --- | --- |
| Synthetic CLI and numerical analysis | Core dependencies in `pyproject.toml` |
| Verification, typing and headless figure and web tests | `dev` extra |
| Webcam acquisition | `capture` extra (OpenCV and MediaPipe) |
| Local HTML interface | `web` extra (FastAPI and Uvicorn), plus `capture` for webcam use |
| Streamlit reports or publication plots | `dashboard` or `figures` extra, respectively |

The [package manifest](../../pyproject.toml) lists the extras and supported
Python versions. The [development guide](../DEVELOPMENT.md#runtime-and-gates)
describes the locked development environment and where the verification runner
stores its receipts. Use the [synthetic review](../SYNTHETIC_REVIEW.md) for a
camera-free PDF and HTML build. The [publication archive](../releases/retained-render/README.md)
indexes the prior standalone build and the published reader workflow.

## Find the implementation

- [Source layout](source.md) and [analysis package](package.md)
- [Scripts and generated outputs](scripts.md)
- [Statistical methods](statistics.md) and [figure implementation](visualization.md)
- [Headless tests](tests.md)

- [API reference](../api/README.md) — generated module and function index for `itrace`.
