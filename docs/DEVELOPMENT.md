# Development and verification

iTrace separates synthetic algorithm verification, recording diagnostics, and
reference-device validation. Passing software gates does not turn the existing
single-participant pilot into a device-accuracy study.

`verification_metrics.json` retains the manuscript's historical evidence.
`development_surface.json` separately binds today's formatter/type-checker file
counts and the historical ledger's exact hash. It records the file surface, not
a successful gate run. Fresh gate results belong in each verification receipt.

## Runtime and gates

Use Python 3.12 or later, as declared in [pyproject.toml](../pyproject.toml), with
the committed `uv.lock`. On a dedicated workstation, source, environments,
caches, and temporary files belong on the approved project storage. Select a
project interpreter and a separate environment before syncing. Check both
`sys.prefix` and `sys.base_prefix`, since a virtual environment on the SSD can
still point to an internal interpreter. Preserve environments belonging to
other active sessions.

```bash
export UV_PROJECT_ENVIRONMENT="${WORK_ROOT}/Local/envs/itrace-dev"
export UV_CACHE_DIR="${WORK_ROOT}/Local/cache/itrace-uv"
export TMPDIR="${WORK_ROOT}/Local/tmp/itrace"
export MPLCONFIGDIR="${WORK_ROOT}/Local/cache/itrace-matplotlib"
export UV_LINK_MODE=copy
mkdir -p "$UV_CACHE_DIR" "$TMPDIR" "$MPLCONFIGDIR"
uv sync --locked --extra dev --python "$PROJECT_PYTHON"
uv run --frozen --no-sync python -c \
  'import sys; print(sys.prefix); print(sys.base_prefix)'
uv run --frozen --no-sync python scripts/verify.py \
  --out-dir "output/verification/$(date -u +%Y%m%dT%H%M%SZ)"
```

Set `WORK_ROOT` to the verified mounted volume and `PROJECT_PYTHON` to the
interpreter selected there. Other machines may use their local environment and
cache directories.

The verification command runs lock validation, lint, formatting, strict mypy,
the manuscript source audit, release metadata and figure integrity, and the full test suite with branch measurement
enabled and the existing 90% total coverage floor. Each run requires a new
directory. Its `summary.json` records commands, statuses, durations, runtime
prefixes, and a digest of Python, browser assets, fixture data, package metadata,
and lock inputs. Logs, JUnit XML, and coverage JSON remain available after a
failure. A source change during execution prevents a passing receipt.

The source digest covers executable/test inputs, not every document or generated
artifact. Inspect rendered products separately. The runner stops on failure and
does not update manuscript metrics or publish a release.

## Core-only and installed-package checks

The [tracked CI workflow](../.github/workflows/ci.yml) configures core tests with
pytest infrastructure on Python 3.12 through 3.15. The separate
development-extra job sets `UV_PYTHON=3.12`. Tests needing matplotlib or FastAPI
skip when those extras are absent. Numerical, I/O, configuration, and
manuscript-source tests still run. The missing-web-extra control uses a real
missing dependency rather than replacing Python's import function.

The full source suite requires the tracked release figures, metadata, and
retained manuscript artifacts. A synthetic-review sparse checkout intentionally
omits some of these files. The historical producer-report comparisons already
handle absent local reports. A fresh full checkout uses the committed aggregate
ledgers and does not require local recordings or producer reports.

Build and test the installed wheel in a fresh environment. Keep that environment
separate from the development environment; run its Python with `-I` so the source
checkout cannot satisfy imports. Check `py.typed`, dashboard assets, a synthetic
analysis, and the installed `itrace demo` command. CI includes those checks and
installs the wheel alongside hash-checked binary dependencies exported from
`uv.lock`. The optional-package jobs install the sdist with each advertised extra and
exercise the real imports. A declared workflow is distinct from a successful
hosted run; publication receipts record the exact commit and hosted result.

The [2026-10-16 manuscript publication receipt](releases/manuscript-2026-10-16-verification.json)
binds the corrected PDF to source commit `310be17`, its successful ten-job hosted
run, and anonymously verified Zenodo files. Its
[revision notes](releases/manuscript-2026-10-16.md) separate the manuscript
archive from the v0.5.0 software release.

## Headless capture checks

The core tests use synthetic arrays and threading events to exercise native
frame timing, missing faces, Stop during startup, cleanup and restart. These
checks need no camera, model or optional capture packages.

With the locked development extra, run `python -m pytest -v -rs tests/test_live_html.py`.
The in-memory WebSocket tests hold detector initialization, camera opening
and a successful synthetic read across disconnect. They check both diagnostic
buffers, cleanup order, a busy retry and a fresh stream. The handler also
accepts an injected source factory taking only the camera index and frame
limit. These tests need the web stack and no capture dependencies.

For detector checks, use Python 3.12 and the
[webcam model setup](../README.md#webcam-model-setup). In a dedicated
environment, install the locked extras, then run without syncing again.

```bash
uv sync --locked --python 3.12 --extra dev --extra capture
uv run --frozen --no-sync --python 3.12 python -c 'import cv2; print(cv2.__version__)'
uv run --frozen --no-sync --python 3.12 python -m pytest -v -rs \
  tests/test_capture.py tests/test_capture_service.py
```

Record the imported OpenCV version and check that `test_eye_crop_jpeg_round_trip`
passes. Both OpenCV distributions in the lock provide the `cv2` module.
Check that `test_tasks_face_landmarker_headless` passes. It runs the configured
model on three blank RGB frames, including two within one millisecond, and
expects no face. It skips without `ITRACE_FACE_LANDMARKER_MODEL` or the capture
dependencies. The legacy smoke test runs only where Face Mesh is available.
The suite uses no camera, recordings or downloads. A passing smoke test checks
the detector interface only. The regular development gate can run without
either capture dependency or a model.

## Python 3.15 core profiling

The local interpreter pin is Python 3.15 and the package metadata declares a
Python 3.12 floor. The hosted core matrix and development-extra jobs above have
their own interpreter settings. The Linux x86-64 installed-wheel check on CPython
3.14.10 and 3.15.2 used binary wheels from the committed lock, including NumPy
2.5.5, SciPy 1.18.1, pandas 3.1.1, and Typer 0.29.3. This check exercised the core
with generated synthetic inputs. The optional capture, dashboard, figures, and
web stacks were outside its scope. Use the capture lane's Python 3.12 setting
for the workflow's capture dependency checks.

CPython 3.15's standard-library sampling and deterministic tracing both
identified the response-phase fraction calculation in `pupil.response_features`.
Each of the five labels previously caused a full pass over the selected
response samples. The calculation now counts selected labels in one pass.
The phase detector still sees the complete stream, including its history before
the response window. Only finite samples inside that window contribute to the
fractions.

The benchmark used three seeded 60-second synthetic sessions at 250 Hz, with
108 analysis calls per run after warm-up. Across seven alternating baseline and
candidate runs on CPython 3.15.2, median wall time fell from 2.50 s to 1.99 s with
the same locked dependencies. The serialized reports for all three sessions
matched exactly. These times describe the synthetic workload on one Linux
runner.

## Numerical contracts

The post-v0.5.0 statistical correction pass adds one-to-one overlap scoring to the
closed-loop sweep, actual percentile endpoints, explicit Monte Carlo standard
errors, moving-block resampling, failed-fit counts, and fixed-family KS refitting.
The [statistical design guide](STATISTICAL_DESIGN.md) specifies assumptions,
compatibility changes, and interpretation. Primary-source checks and their access
limits are retained in [the scholarship review](SCHOLARSHIP_REVIEW_20261015.md).
The archived v0.5.0 ledger is preserved byte-for-byte at
`releases/v0.5.0-verification.json`; current development does not change the
published Git tag or Zenodo payload.

- Synthetic-domain validation chooses gaze-gap preprocessing from finite input
  masks before analysis. Bounded gaps of at most 0.08 s are interpolated; remaining
  invalid edge samples are dropped and reported. Long bounded gaps remain errors.
  This explicit benchmark policy does not change the raw recording pipeline's
  missing-data policy or use library exceptions to select a method.
- Streams own read-only float64 snapshots. Raw NaN measurements and defective
  clocks remain representable for diagnostics; differentiation requires finite,
  strictly increasing timestamps.
- Irregular gaze timing selects a gradient on the actual clock. Uniform timing
  selects Savitzky-Golay differentiation. Missing measurements are not fixations,
  and saccade gap merging cannot bridge unknown samples.
- A pupil CSV with a unit column must use one valid unit on every row. With no
  unit column, the documented default remains `relative`.
- Pupil interpolation uses elapsed time and rejects a trace with no remaining
  anchors after blink padding. Short-input smoothing preserves length and constant
  values; `smooth_window` controls its edge-padded fallback. The SOS padding rule
  follows [SciPy's documented default](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.sosfiltfilt.html).
- A zero-MAD pupil trace flags nonmedian values. No variance floor hides spikes.
- Configuration rejects nonfinite values, booleans masquerading as numbers,
  fractional integer settings, and malformed windows. Report validation checks
  nonnegative integer counts, finite duration, and event-list totals.

## Private-study development

[PRIVATE_STUDY.md](PRIVATE_STUDY.md) is the operator and manifest reference.
`src/itrace/study/` owns the camera-independent protocol, native-clock records,
calibration, journal, exports, and reconstruction. `live/capture_service.py` owns
the capture worker; `live/study_server.py`, `live/study_control.py`, and
`live/study_routes.py` connect it to `study_cli.py` and `web_static/study*`.
Use the existing `capture` and `web` extras; the interface adds no dependency.

Preserve frozen trial order and input bytes. Readiness requires measured setup,
active capture, nine fit targets, five separate held-out targets, and a current
confirmed browser/host clock exchange. Actual rAF callback timestamps and image
CSS rectangles accompany presentation events. Raw capture timestamps and frame
indices remain native, with epoch/quality diagnostics. Browser connection loss
invalidates readiness; do not resume scored collection after interruption.

After trials, five held-out positions repeat with the initial fit frozen. Keep
behavioral completion, post-validation adequacy, explicit responses, omissions,
and technical interruptions separate in reports. Reconstruction uses durable
clock/events and saved dwell means; it does not rerun a camera or resume trials.
Inspect session provenance for the actual source/installed-package bindings;
an available source digest is not a clean-Git attestation.

Focused checks live in `tests/study/`, `tests/test_capture_service.py`, and
`tests/test_study_server.py`; run the applicable checks in an existing verified
environment. Software/synthetic browser checks do not establish hardware validity.
Camera availability and finite gaze depend on the intended runtime, current
permissions, framing and illumination. Run `camera-probe` there; a failed probe
must remain a failed observation. Neither successful access nor synthetic browser
checks establish real gaze adequacy or reference-device accuracy.

`study-check` validates the frozen manifest/images, checks the web/capture module
surface and probes private storage without opening a camera or creating a
session. Its receipt binds current runtime/source bytes; it cannot certify a
future session. Live `capture_quality` reports a recent window using the declared
collection duration/sample/fraction settings. The initial calibration button waits
for fresh finite face-valid samples, while post-validation remains attemptable
with poor gaze so inadequacy can be retained explicitly.

Keep private manifests, PNGs, answers, identifiers, and session records outside
public source. This workflow leaves the original scientific publications,
manuscript, historical ledgers, figures, and release evidence untouched.

## Live analysis and exports

This section describes the separate stock `live-html` diagnostic workflow.

A single worker constructs, advances and closes the source on demand. The
WebSocket remains able to observe disconnects during native operations. Once
the server observes a disconnect, a frame still in flight cannot enter the
rolling or experiment buffer. Previously accepted samples remain exportable.
The diagnostic clock stays relative to camera startup. A new connection
receives close code 1013 while the previous owner is active or cleaning up.
There is no fixed deadline for a native operation to return.

The dashboard plots the effective threshold computed by the Python analysis,
including zero. Export sends the last displayed detector method, requested
threshold, and PSO selection. The report records those settings, including partial
and failed analyses. Export analyses the retained session; the display analyses
its rolling window, so their event counts can legitimately differ when the
retained session exceeds that window. Calibration continues to provide a separate
coordinate series; the primary detector operates on raw gaze.

Blink interpolation and zero-phase filtering are offline transforms. The standalone
`PhaseDetector` is causal; placing it after those transforms does not make the full
pipeline causal. A browser smoke test with synthetic frames verifies orchestration
and display behavior, not webcam performance.

## Manuscript and evidence

```bash
uv run --frozen --no-sync python scripts/audit_crossrefs.py
uv run --frozen --no-sync python scripts/render_manuscript.py \
  --metrics-json docs/verification_metrics.json
```

Rendering and auditing use the same section discovery. Administrative Markdown
never enters the paper. Rendering fails on warnings or unresolved references and
stages Markdown, text, LaTeX, and PDF before replacing reader outputs. Failed
staging directories retain the input and intermediate files. Missing empirical
ledgers yield explicit unavailable tokens; malformed existing ledgers fail.

The [manuscript verification ledger](verification_metrics.json) supplies the
recorded software checks for the paper. Follow [Runtime and gates](#runtime-and-gates)
for current source-bound results and their JUnit, coverage, and gate receipts.
The [v0.4.1 release ledger](releases/v0.4.1-verification.json) preserves its original
summaries, including their discrepancies. Dated audit notes retain their original numbers.

Empirical summaries describe their recorded collection epoch. If local pilot
exports are absent, do not regenerate those summaries as though new raw evidence
were available. Their figures can be rendered from retained summary JSON, with
that source stated explicitly; this is not a reanalysis of missing session
records. Regenerate synthetic figures and verification badges separately.

For a full refresh using the recorded empirical summaries, run
`uv run python scripts/generate_figures.py --reuse-empirical-summaries`.
The default command requires the source exports and preflights them before any
figure/ledger writes. `figure_manifest.json` records the empirical source mode.

[RELEASING.md](RELEASING.md) describes the version/DOI checks, distribution
smoke tests, commit-bound asset inventory, and public download verification.
