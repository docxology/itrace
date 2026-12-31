# iTrace — open-source webcam eye-movement analysis

[Documentation](docs/README.md) · [Manuscript](docs/manuscript/README.md)

- [Synthetic review](docs/SYNTHETIC_REVIEW.md) for offline verification that excludes participant-derived values and figures.
- [Published-reader render](docs/PUBLISHED_READER.md) for the full paper using checksum-pinned values and figures from the public edition.

<p align="center">
  <a href="https://github.com/docxology/itrace/actions/workflows/ci.yml"><img alt="ci.yml workflow status on main" src="https://github.com/docxology/itrace/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://doi.org/10.5281/zenodo.20614908"><img alt="Digital Object Identifier (DOI), concept record: 10.5281/zenodo.20614908" src="https://zenodo.org/badge/DOI/10.5281/zenodo.20614908.svg"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue"></a>
  <img alt="Requires Python 3.12 or newer" src="https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white">
</p>

<p align="center">
  <img src="output/figures/synthetic_replay.gif" alt="Animated synthetic gaze replay. Left: a gaze trajectory in degrees of visual angle is traced point by point. Right: the matching pupil-size proxy over six seconds with a moving time cursor." width="760">
</p>

A real, installable Python toolkit for the three webcam eye-tracking signals —
**gaze trajectory, saccade direction & dynamics, and pupil diameter** — built as
a pure NumPy/SciPy analysis core (algorithmically verified against synthetic
ground truth; see [Validation status](#validation-status--read-this-carefully))
with an optional, thin webcam + MediaPipe capture shell.

> The design principle: the hardware-fragile part (camera, MediaPipe) is a
> thin optional layer around a pure scientific kernel. The kernel is
> algorithmically verified against synthetic ground truth, so the scientific
> methods are regression-protected *and* the whole test suite runs headless with
> zero optional dependencies.

## License and citation

iTrace is MIT-licensed and openly released at
https://github.com/docxology/itrace. The archived v0.5.0 baseline is on Zenodo at
DOI [10.5281/zenodo.23403300](https://doi.org/10.5281/zenodo.23403300) (concept
DOI [10.5281/zenodo.20614908](https://doi.org/10.5281/zenodo.20614908)
identifies the version family).

The corrected manuscript from source commit
[`310be17`](https://github.com/docxology/itrace/commit/310be17ace8ae61621afe01329356427a3e6c861)
is published at DOI
[10.5281/zenodo.23419306](https://doi.org/10.5281/zenodo.23419306):
[download the PDF](https://zenodo.org/records/23419306/files/itrace-manuscript-2026-10-16.pdf?download=1).
This is the manuscript revision `manuscript-2026-10-16-310be17`; the software
release remains v0.5.0. See the
[revision notes and publication verification](docs/releases/manuscript-2026-10-16.md)
for statistical and scholarly corrections, artifact checksums, and hosted CI.
Historical manuscript checks are retained in `docs/verification_metrics.json`;
run the source-bound verification below for current development checks.
The repository URL is fixed here, in
`pyproject.toml`, in `docs/verification_metrics.json`, and in `CITATION.cff` so
the release and manuscript citation metadata stay aligned. See
[`LICENSE`](LICENSE) and [`CITATION.cff`](CITATION.cff).

## What it computes

| Signal | Module | Algorithm (cited) |
|--------|--------|-------------------|
| Pixels → degrees of visual angle | `geometry` | `pix2deg`/`deg2pix`, iris-offset → eyeball rotation |
| Velocity | `velocity` | Savitzky–Golay (uniform), central-difference (variable dt) |
| Fixations / saccades | `saccades` | I-VT & I-DT (Salvucci & Goldberg, 2000) |
| Microsaccades | `saccades` | Engbert & Kliegl (2003), median-based threshold |
| Saccade dynamics | `mainsequence` | main sequence: saturating + power-law fit |
| Scanpath | `encoding` | direction-character + n-gram encoding |
| Pupil preprocessing | `pupil` | blink detect/interpolate, MAD reject, low-pass, baseline |
| Real-time pupil phase | `pupilphase` | causal dilation/constriction/peak/trough (rtPupilPhase-style) |
| Eye-crop pupil segmentation | `pupilseg` | pure dark-component segmentation; pixels or pupil/iris-relative only |
| Calibration + quality | `calibration` | affine screen-space calibration, RMS/p95 error, dropout/gap/jitter quality |
| **3-D eye forward model** | `eyemodel` | parameterised eyeball + pinhole projection → MediaPipe-shaped landmarks |
| **Animated closed loop** | `scene` | 3-D gaze trajectory → projection → estimation → recovery vs truth |
| **Noise power analysis** | `power` | idealized landmark-noise sensitivity, with 95% CIs |
| Configurable analysis | `config`, `pipeline` | fixed/adaptive I-VT, merge-gap repair, PSO, pupil/capture/figure configs |
| Synthetic sessions | `synthetic` | seeded gaze + saccade + PSO + blink + pupil truth |
| Synthetic validation | `validation` | within-domain recovery, cross-domain stability, live plausibility diagnostics |
| External event benchmarks | `benchmark` | caller-supplied truth/comparator scoring; no bundled device validation |
| Guided empirical sessions | `experiments` | derived live trial protocols and session-specific quality/target-residual reports |
| Live capture (optional) | `capture` | OpenCV + MediaPipe Face Landmarker or legacy Face Mesh, binocular diagnostics, relative proxy |
| Local HTML orchestrator (optional) | `live` | FastAPI/WebSocket backend + native Canvas/SVG diagnostics |
| Private visual study (optional) | `study`, `live.study_*`, `study_cli` | frozen local PNG protocol, measured setup, calibration, responses, durable private records |

## Install & run

```bash
uv sync --extra dev            # core + test toolchain
uv run pytest --cov=itrace     # green, no-mocks, ≥90% coverage
uv run itrace demo             # synthesize → analyse → print recovered events
```

Optional backends (not required for the core or the tests):

```bash
uv sync --locked --python 3.12 --extra capture  # OpenCV + MediaPipe
uv sync --extra dashboard      # streamlit + plotly (live dashboard)
uv sync --extra figures        # matplotlib (publication figures)
uv sync --extra web            # FastAPI + uvicorn local HTML orchestrator
uv sync --locked --python 3.12 --extra all      # capture + dashboard + figures + web
```

### Webcam model setup

For `record`, `camera-probe`, `live-html` and `study`, the locked MediaPipe
package needs a local **Face Landmarker** model. See Google's
[model documentation](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker#models).
Save the [official float16 version 1 bundle](https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task)
outside the checkout and set its path in the shell launching iTrace. For example,
if you saved the file under `$HOME/models`, run

```bash
export ITRACE_FACE_LANDMARKER_MODEL="$HOME/models/face_landmarker.task"
```

iTrace never downloads the model. It rejects URIs and network share paths
(UNC) before checking the file. Use local storage and verify that any mounted
directory, mapped drive or symbolic link also points to local storage. Keep
the model URL, revision and file SHA-256 with your local setup notes.

An explicit path selects Tasks. With the variable unset, installations that
provide legacy Face Mesh still use it. Core analysis and replay need no model.
See the [headless capture checks](docs/DEVELOPMENT.md#headless-capture-checks)
to test the model without a webcam.

## CLI

For a complete development check with retained logs, runtime identity, coverage,
and JUnit results, see [Development and verification](docs/DEVELOPMENT.md):

```bash
uv sync --locked --extra dev
uv run --frozen --no-sync python scripts/verify.py --out-dir output/verification/new-run
```

Each verification run requires a new output directory. The CI workflow also
checks a core-only environment and an installed wheel. Numerical stream, unit,
missing-data, and filtering contracts are documented in the development guide.

```bash
itrace demo                            # end-to-end synthetic demo
itrace analyze gaze.csv --out report.json --pupil-csv pupil.csv
itrace analyze gaze.csv --config-json analysis.json --velocity-threshold 35
itrace stats gaze.csv --out stats.json       # stats + quality + event bootstrap CIs
itrace validate-recording gaze.csv --pupil-csv pupil.csv --out validation.json
itrace synthetic-validation --out synthetic_validation.json --repetitions 5
itrace calibrate points.csv --out calibration.json --apply-gaze raw_gaze.csv
itrace benchmark truth_events.csv --gaze-csv gaze.csv --out benchmark.json
itrace experiment-report experiment_manifest.json live_capture_records.csv --out experiment_report.json
itrace figures --out-dir output/figures --animations  # gallery-only CLI path (figures extra)
itrace record --camera 0 --out gaze.csv --pupil-out pupil.csv --records-out capture.csv
itrace camera-probe --camera 0 --frames 5    # clean dependency/camera probe
itrace camera-probe --camera 0 --frames 5 --backend-logs  # include MediaPipe/OpenCV logs
itrace live-html --camera 0 --output-dir output/live-html  # local HTML app (web + capture)
itrace dashboard                              # needs the dashboard extra
```

For the publication/manuscript figure set, run the script-level refresh path
when the empirical source exports required by the manifest are available:

```bash
uv run python scripts/generate_figures.py
```

For a checkout without the local session exports, preserve the recorded
empirical summaries explicitly:

```bash
uv run python scripts/generate_figures.py --reuse-empirical-summaries
```

## Private webcam visual study

The separate `study` interface runs a local, single-participant visual task from
a versioned private manifest and hash-bound PNGs. It requires the existing
`capture` and `web` extras and [webcam model setup](#webcam-model-setup).
Measure display dimensions and viewing distance,
confirm private derived storage, and enter fullscreen before starting capture.
Window and display pixel dimensions are detected automatically. Physical screen
dimensions and eye-to-screen distance still require measurement. A stopped or
reloaded session has a save-and-start-fresh action; repeated requests preserve
the earlier records and never resume scored trials.
The sequence is nine calibration targets, five held-out targets, practice/scored
trials in frozen order, then five repeated held-out checks using the initial fit.
The browser records actual requestAnimationFrame callback timestamps, image
rectangles, key/click responses, and deadline omissions; these are software timing
estimates, not physical display-onset measurements.

```bash
itrace study-check --manifest PRIVATE/study.json --output-dir PRIVATE/sessions
itrace camera-probe --camera 0 --frames 15
itrace study --manifest PRIVATE/study.json --output-dir PRIVATE/sessions
itrace study-report SESSION_DIR --out NEW_REPORT
```

`PRIVATE` denotes operator-selected storage outside this public checkout;
`SESSION_DIR` is the allocated session directory and `NEW_REPORT` must not exist.
Durable partial records support offline report reconstruction, not trial resumption.
Connection loss invalidates readiness; retain the partial session and start a new
session. Completion does not establish adequate post-session gaze quality. This
interface supports N=1 exploratory diagnostics, with no population/device accuracy,
physical pupil-mm, or saccade-onset claims. Camera access alone does not validate
gaze quality; each session needs its own live and held-out checks. See [Private study](docs/PRIVATE_STUDY.md)
for the manifest contract, operator steps, exports, and failure handling.
The [self-experiment run guide](docs/RUN_SELF_EXPERIMENT.md) gives the complete
preflight, launch, calibration, collection and recovery sequence. Keep the server
in a dedicated terminal or operator-managed service so restarting an agent host
does not terminate it.
Use a separately locked environment for generative-model workflows. The
[GNN compatibility guide](docs/GNN_COMPATIBILITY.md) records the current
dependency boundary and how to check the selected GNN installation.

The original scientific publications, manuscript, pilot ledgers, figures, and
release evidence are unchanged by this interface.

## Live HTML orchestrator

`live-html` remains the separate diagnostic workflow; it does not run the private
PNG trial protocol or write private-study session bundles.

**Stop** closes the diagnostic WebSocket. Once the server sees the disconnect,
it skips opening the camera if the detector is still loading. If the camera
is opening, it releases the device without starting a read. A read already in
progress may finish, but its result is discarded. Samples already retained
remain available for export. The page can stop displaying frames before the
device finishes closing. If Start reports that capture is busy, wait for
cleanup and retry. Only one stream can own this server's camera at a time.

`itrace live-html` runs a local, single-user FastAPI app whose browser page is
only a thin orchestrator. The Python backend still owns webcam capture,
MediaPipe landmark extraction, gaze/pupil estimation, event detection, rolling
statistics, and export. The first viewport centers a large zoomed JPEG crop of
the detected eye region with its bounding box, FPS, camera status, and face
status. The lower panels use native browser Canvas/SVG to inspect the rolling
gaze trace, x/y time series, speed with threshold and saccade spans, pupil
proxy, event raster, scanpath, direction polar plot, amplitude histogram, and
main-sequence scatter. The publication gallery also includes a Python-rendered
statistical diagnostics composite for robust amplitude shape (median/IQR,
Bowley skewness, IQR outside values, seeded bootstrap median/IQR intervals),
AIC/AICc/BIC/KS distribution comparison with Akaike weights,
seeded bootstrap lowest-AIC winner stability,
best-fit QQ and P-P/CDF residual diagnostics with integrated and tail-weighted
fit distances plus a DKW/Massart reference band,
main-sequence bootstrap uncertainty,
BCEA-style fixation stability, and scanpath transition probabilities, with the plotted values written first to
`output/figures/statistical_diagnostics.json`. The same refresh writes
`output/figures/statistical_interpretation_ledger.json` and `.png`, which map
each statistical value to its estimand, scholarship basis, source artifact, and
explicit non-claim boundary. A validation panel runs the Python synthetic-domain
suite from the browser, plots per-domain saccade-recovery F1 with bootstrap
intervals, and keeps live webcam diagnostics explicitly labelled as
plausibility checks rather than reference-device validation.

After [webcam model setup](#webcam-model-setup), run it locally with

```bash
uv run --locked --python 3.12 --extra capture --extra web itrace live-html \
  --camera 0 --output-dir output/live-html
```

For the single-pilot empirical recording used by the manuscript case-study
section, keep all derived artifacts under the pilot-scoped output root and let
the backend allocate the next `local_pilot_###` session directory:

```bash
uv run --extra capture --extra web itrace live-html \
  --camera 0 --host 127.0.0.1 --port 8766 \
  --output-dir output/empirical_pilot \
  --empirical-manifest docs/empirical_sessions_manifest.json \
  --open-browser
```

No live-session files are written unless `--output-dir` is supplied and the
browser export button is pressed. During live viewing the local WebSocket may send a transient
JPEG eye crop to the browser for display; that image stream is not written by
the default export path. Export writes gaze CSV, relative-pupil CSV,
capture-record CSV, a JSON analysis report, and, when live calibration has been
fitted, `calibration.json` plus `live_gaze_calibrated.csv`. Calibration uses a
Python `AffineCalibration` fit against the current target plane (default ±15°
visual angle), but the workflow is backend-owned: the browser steps through
targets, the Python server aggregates finite recent samples for each target, and
the fit is made from those session points. The browser displays raw vs
calibrated coordinates but does not estimate calibration itself. The live webcam
pupil value is a relative algorithmic proxy; the app is a method-plumbing and
diagnostic interface, not a reference-device validation.

The live page also includes a guided empirical-session panel. The backend
creates a default 30 s fixed-gaze trial, 30 s reading trial, and 30 s
center/four-corner saccade-grid trial. The browser renders the target prompts
and countdown, while Python records trial windows, slices the derived
`CaptureSample` stream, fits calibration only from marked target intervals, and
reports held-out target residuals, jitter, drift, finite-gaze fraction,
pupil-valid fraction, and target acquisition latency. Export remains
privacy-preserving by default: it writes derived gaze/pupil/capture CSVs,
`target_schedule.csv`, `experiment_manifest.json`, and
`experiment_report.json`; it does not write raw eye video or persisted eye-crop
images. When `--empirical-manifest` is supplied, or when
`docs/empirical_sessions_manifest.json` exists in the current working
directory, each started guided session is preassigned the next unused
`local_pilot_###` session ID and matching `R###` replicate ID. The final
required trial automatically saves the experiment bundle to
`output/empirical_pilot/local_pilot_###/experiment/` and upserts the
manifest entry with the participant, device, condition, consent, reference, and
repo-relative report path metadata. It also refreshes the machine-readable
readiness ledger at `docs/empirical_sessions_summary.json`, including the
remaining session, replicate, condition, and reference-evidence blockers. The
matplotlib summary figure is still regenerated by
`scripts/aggregate_empirical_sessions.py` or the publication figure refresh
path.

For v1 collection, set the session-panel metadata before starting each session.
Checked-in rows are `R001`-`R002` as `indoor_office_daylight` and `R003`-`R005`
as `indoor_office_dim`; the optional future-validation schedule (12 sessions
total) adds `R006`-`R008` as `indoor_office_backlit` and `R009`-`R012` as
`indoor_office_daylight` per `docs/empirical_sessions_summary.json`. A
non-`none` `reference_kind` does not count as reference evidence until that row
also has a valid repo-relative `reference_artifact` JSON. Manual-annotation
artifacts store derived target-window audit rows only; raw video and persisted
eye-crop images remain outside the default workflow.

After the final guided trial auto-saves, hydrate the single-pilot manuscript
metrics and figure with the report path shown in the interface:

```bash
uv run python scripts/summarize_empirical_pilot.py \
  --report output/empirical_pilot/local_pilot_XXX/experiment/experiment_report.json
uv run python scripts/aggregate_empirical_sessions.py \
  --manifest docs/empirical_sessions_manifest.json
uv run python scripts/generate_figures.py
uv run python scripts/render_manuscript.py \
  --metrics-json docs/verification_metrics.json \
  --empirical-json docs/empirical_pilot_metrics.json
```

Dashboard experiment auto-save adds each new derived session to
[`docs/empirical_sessions_manifest.json`](docs/empirical_sessions_manifest.json)
when the manifest is configured and immediately refreshes the generated
readiness JSON. Manually collected sessions should be added to the same ledger
before rerunning the aggregate step for the figure. The generated
[`docs/empirical_sessions_summary.json`](docs/empirical_sessions_summary.json)
records available sessions, distinct within-subject/device replicates,
conditions, participant/device scope, reference-candidate count, validated
reference-evidence count, current diagnostic-v1 readiness, and the separate
future validation scope. For the planned v1 data collection, participant and
device counts are descriptive because the design is intentionally one
participant on one device across five repeated sessions. Planned sessions can be
listed before data exist; available sessions must include `session_group` and
`replicate_id` metadata and point to repo-relative derived
`experiment_report.json` files, not raw video. With the current checked-in
ledger, `R001`-`R005` satisfy the five-session diagnostic release gate across
the two collected conditions. The retained future validation target still needs
seven more exports, `indoor_office_backlit`, and a real `reference_device`,
`public_dataset`, or `manual_annotation` lane backed by a valid
`reference_artifact` before device-validation wording is allowed.

`output/figures/synthetic_empirical_range_bridge.json` and `.png` then place
the N=1 local session values beside matching synthetic-domain, idealized
landmark-noise, and statistical-diagnostic variables. Rows are explicitly
labelled as observed local scale, stress-domain only, or not directly
comparable; the bridge contextualizes synthetic defaults and stress ranges but
is not a reference-device validation.

## Visual outputs

The gallery and live UI are regenerated artifacts, not hand-drawn README art:

![Live HTML browser smoke](output/live-html/browser-smoke.png)

![Graphical abstract](output/figures/graphical_abstract.png)

![Single-pilot empirical summary](output/figures/empirical_pilot_summary.png)

![Empirical-session intake summary](output/figures/empirical_sessions_summary.png)

![Synthetic-to-empirical range bridge](output/figures/synthetic_empirical_range_bridge.png)

![Statistical interpretation ledger](output/figures/statistical_interpretation_ledger.png)

![Quality diagnostics dashboard](output/figures/session_dashboard.png)

![Calibration residuals](output/figures/calibration_residuals.png)

## Config, validation, and calibration

`--config-json` accepts an `AnalysisConfig`-shaped JSON object. Values from the
file override defaults, and explicit CLI options override the file:

```json
{
  "detection": {
    "method": "adaptive_ivt",
    "velocity_threshold_deg_s": 35.0,
    "include_pso": true,
    "include_smooth_pursuit": true,
    "reject_edge_events": true
  },
  "pupil": {
    "blink_threshold": 0.02,
    "baseline_window_s": [0.0, 0.5],
    "response_window_s": [0.5, 2.0]
  }
}
```

`itrace validate-recording` runs the real analysis pipeline after safe short-gap
interpolation and writes recording quality, event plausibility, pupil validity,
calibration availability, report-structure validation, warnings, and errors.
`itrace synthetic-validation` runs seeded domains (`clean_desktop`,
`webcam_jitter`, `head_drift`, `low_light_dropout`) and reports within-domain
bootstrap summaries plus cross-domain stability gaps for saccade recovery,
amplitude/direction/peak-velocity error, gaze finite fraction, and pupil
validity. The same suite backs the live HTML validation panel. Live webcam
diagnostics report sampling regularity, finite gaze fraction, pupil-valid
fraction, path length, dispersion, and warnings, but they intentionally do not
compute F1 because no live reference truth exists.
The built-in domain metadata is also available as a machine-readable registry
through `itrace.validation.validation_domain_registry()`, and
`itrace.validation.acceptance_threshold_presets()` exposes the named `demo`,
`webcam_exploratory`, and `reference_device_comparison` threshold presets with
their truth boundaries. Fixture examples for affine calibration and
`validate-recording` JSON live under `tests/fixtures/calibration/` and
`tests/fixtures/validation/`.
`itrace calibrate` fits an affine mapping from `raw_x,raw_y,target_x,target_y`
CSV columns and can apply that mapping to an existing gaze CSV.

`itrace benchmark` compares iTrace or externally predicted saccade intervals
against caller-supplied truth/comparator CSV files. It reports interval-overlap
precision/recall/F1 plus timing and amplitude errors, and every payload carries a
truth-boundary field stating that no bundled real-device validation is claimed.

## Library

Gaze coordinates default to downward-positive `y`. Landmark samples and the
3-D scene declare `GazeYAxis.UP` because positive pitch points up. The gaze CSV
writer adds a `y_axis` column for upward-positive streams and keeps the numeric
coordinates in their original frame. A `t,x,y` file without an axis column
uses the screen convention. Full capture records carry the optional
`gaze_y_axis` field. Both formats replay the declared frame when it is present.

Affine and polynomial calibrations accept `target_y_axis` when applying to a
stream. The default is the screen convention. The browser calibration targets
and their calibrated gaze export use upward-positive coordinates.

```python
import itrace
from itrace import pipeline, synthetic
from itrace.calibration import AffineCalibration, calibration_error, robust_gaze_quality
from itrace.config import AnalysisConfig, DetectionConfig, PupilConfig

gaze, truth = synthetic.gaze_with_saccade(amplitude_deg=10.0, direction_deg=0.0)
pupil, _ = synthetic.pupil_sine_with_blink()
report = pipeline.analyze_session(gaze, pupil)

print(len(report.saccades), report.saccades[0].amplitude_deg)  # 1, ~10.0
print(report.scanpath)                                         # 'R'
print(report.pupil["n_blinks"])                                # 1.0

# Adaptive I-VT + PSO reporting without breaking the old fixed-threshold API.
cfg = AnalysisConfig(
    detection=DetectionConfig(method="adaptive_ivt", include_pso=True, merge_gap_s=0.012),
    pupil=PupilConfig(blink_threshold=0.02, smooth_cutoff_hz=4.0),
)
session_gaze, session_pupil, session_truth = synthetic.synthetic_session()
session_report = pipeline.analyze_session(session_gaze, session_pupil, config=cfg)
print(session_report.quality["detection_threshold_deg_s"])
print(session_report.quality["dropout_fraction"], session_report.quality["longest_gap_s"])
print(robust_gaze_quality(session_gaze)["valid_sample_fraction"])
print(len(session_truth.saccades), len(session_report.psos))

# Optional affine calibration when you have known target points.
cal = AffineCalibration.fit(raw_x=[0, 1, 0], raw_y=[0, 0, 1], target_x=[1, 3, 1], target_y=[-1, -1, 1])
print(calibration_error(cal, [0, 1, 0], [0, 0, 1], [1, 3, 1], [-1, -1, 1])["rms_error_deg"])

# Full closed loop: 3-D eye animation → projection → estimation → recovery
from itrace import scene
result = scene.closed_loop()
print(result.metrics["gaze_rms_deg"])   # ~0.16  (recovered vs 3-D truth)
print(int(result.metrics["n_saccades"]))  # 3

from itrace import validation
suite = validation.synthetic_validation_suite(repetitions=3)
print(suite["cross_domain"]["macro_saccade_f1"])

# Per-eye landmark diagnostics without importing MediaPipe.
from itrace import capture
binocular = capture.iris_landmarks_to_binocular_sample(landmarks, t=0.0)
print(binocular.vergence_x_deg, binocular.asymmetry_deg)

# Pure eye-crop pupil segmentation. Units are explicit: pixels by default,
# pupil/iris-relative only when the caller supplies an iris-radius normalizer.
from itrace import pupilseg
segmentation, pupil_sample = pupilseg.segment_pupil_sample(eye_crop, t=0.0)
print(segmentation.confidence, pupil_sample.unit)

# External event benchmark: the truth file is supplied by the caller.
from itrace import benchmark
payload = benchmark.benchmark_payload(truth_saccades, {"itrace": report.saccades})
print(payload["truth_boundary"])

# Derived empirical session report from a live export.
from itrace import experiments
protocol, trials = experiments.load_experiment_manifest(experiment_manifest)
samples = experiments.read_capture_records_csv(live_capture_records)
empirical = experiments.experiment_report(samples, protocol, trials)
print(empirical["heldout_target_error"], empirical["truth_boundary"])
```

### Package map

Generated on 2026-11-12 from the `import` statements under `src/itrace/`. An arrow from A to B means code in A imports B; arrows already implied by a longer path are left out, so the picture shows layering rather than every edge. It shows 14 of the package's 34 top-level parts: the largest ones that import or are imported by others.

```mermaid
flowchart TB
    accTitle: Internal dependency map of the itrace package
    accDescr: Generated from import statements in src/itrace. Each box is a subpackage or module of the package; an arrow from A to B means code in A imports B; arrows already implied by a longer path are omitted. Most-imported: types, stats, experiments.
    n_viz["viz/"]
    n_stats["stats/"]
    n_study["study/"]
    n_live["live/"]
    n_empirical["empirical.py"]
    n_experiments["experiments.py"]
    n_capture["capture.py"]
    n_validation["validation.py"]
    n_cli["cli.py"]
    n_synthetic["synthetic.py"]
    n_detection["detection.py"]
    n_types["types.py"]
    n_pupil["pupil.py"]
    n_calibration["calibration.py"]
    n_live --> n_study
    n_viz --> n_empirical
    n_study --> n_capture
    n_validation --> n_calibration
    n_validation --> n_stats
    n_calibration --> n_types
    n_capture --> n_types
    n_cli --> n_viz
    n_cli --> n_live
    n_detection --> n_types
    n_empirical --> n_experiments
    n_experiments --> n_validation
    n_experiments --> n_capture
    n_live --> n_empirical
    n_pupil --> n_types
    n_stats --> n_pupil
    n_synthetic --> n_types
    n_validation --> n_synthetic
```

## Accuracy & limits (read before trusting a number)

Consumer-webcam tracking is **not** IR-pupillometer-grade. Real-frame gaze error
depends on the dataset, camera, pose, lighting, model, and calibration protocol;
public webcam/mobile datasets such as GazeCapture and MPIIGaze and appearance
models such as L2CS-Net report their own protocol-specific error measures rather
than a universal webcam constant. Webcam pupil diameter likewise requires a
dedicated segmentation, calibration, or learned-model path; iTrace now includes a
pure eye-crop `pupilseg` helper, but it reports pixel diameter or
pupil/iris-relative size only and does not infer millimetres. The live MediaPipe
path remains a relative proxy. These bounds constrain study design; iTrace
surfaces them rather than hiding them. See
[`docs/RESEARCH_BRIEF.md`](docs/RESEARCH_BRIEF.md) for the full ecosystem survey
that motivated the design.

Guided empirical sessions narrow the local uncertainty without closing the
device-validation gap. A 30 s fixed-gaze trial can estimate session jitter and
drift; a reading trial can estimate scanpath and sampling quality during natural
viewing; a center/four-corner saccade-grid trial can estimate calibration
residuals and target acquisition latency on the current screen. Those are
session-specific parameters from prompted targets, not a reference eye-tracker
accuracy study.

## The 3-D forward model & closed loop

iTrace ships a 3-D eyeball forward model ([`eyemodel`](src/itrace/eyemodel.py))
and an animated closed loop ([`scene`](src/itrace/scene.py)) that exercise the
*whole* system end-to-end:

```
3-D eyeball (true yaw/pitch/pupil)
   → perspective pinhole projection → MediaPipe-shaped landmarks
   → capture.iris_landmarks_to_sample → GazeStream
   → pipeline (saccade detection + pupillometry)
   → recovered signals  ⟶ compared against the 3-D truth
```

Render it: `uv run python scripts/generate_loop_animation.py` writes
[`output/figures/closed_loop.gif`](output/figures/) (3-D eye + recovered gaze +
pupil) and a static `closed_loop_summary.png`.

The forward model (3-D sphere + perspective projection) and the estimator
(an arcsine sphere approximation) are **independent formulations**, so for the
discrepancy they *don't* share the loop is a real test, not a tautology —
recovered gaze RMS vs the 3-D truth is **0.16°** for gaze within ±15° and the
three scripted saccades are recovered exactly.

**What this is — and is not.** This is *internal-consistency / algorithmic
verification*: the tested cases expose sign flips, axis swaps, unit errors, and
frame mismatches. It is **not** device validation. The 0.16° residual is conditional
on two model formulations and their shared assumptions. It establishes no
quantitative lower or upper bound on real-world error. Shared idealisations are
invisible to the loop:

| Shared idealization (loop is blind to it) | Real-world reality |
|---|---|
| Pinhole projection, no lens distortion | webcam lens distortion, foreshortening |
| No corneal refraction | entrance-pupil geometry differs from physical pupil geometry |
| Perfectly spherical eyeball | aspheric cornea |
| Zero kappa angle (optical = visual axis) | individual visual/optical-axis offsets |
| Synthetic landmarks | real MediaPipe noise, bias, head-pose/occlusion failures |

The recovered **pupil** is a near-identity check, not a recovery: the projected
pupil/iris ratio is a monotone function of the true pupil radius, so r ≈ 1.0 is
expected by construction — treat it as a *consistency check* that deblinking and
the pipeline preserve the signal, not as evidence of pupil-size accuracy.

## Noise-sensitivity analysis

The [statistical design guide](docs/STATISTICAL_DESIGN.md) documents IID and
moving-block resampling, failed-fit counts, fitted-null KS calibration, and the
limits of event-level inference. The manuscript includes a generated synthetic
resampling-sensitivity figure with its JSON source and analytic reference.

A **sensitivity / robustness sweep** (not a hypothesis-testing power calculation):
how does recovery degrade as observation noise grows? Webcam noise is modelled —
deliberately *idealized* — as i.i.d. Gaussian landmark-localisation jitter of
standard deviation σ (normalised image units); `power.run_noise_sweep()` injects
it and runs a seeded Monte-Carlo sweep (mean ± 95% bootstrap percentile CI,
25 trials/level):

```bash
uv run python scripts/generate_power_figure.py     # -> output/figures/noise_power.png
uv run python scripts/generate_orbs_animation.py   # -> output/figures/eye_orbs.gif (floating orbs)
```

The current [noise table](output/figures/noise_summary.md) and
[machine-readable thresholds](output/figures/noise_metrics.json) come from one
regenerated sweep. The development scorer uses greedy **one-to-one positive
overlap**, penalizing fragmented and merged detections. Its results supersede
the archived release's many-to-many overlap sweep; historical release assets are
unchanged. Overlap F1 describes event recovery, not onset/offset accuracy or a
universal webcam timing limit. Pupil correlation remains conditional on the
separate `pupil_noise_scale` assumption.

Intervals are shown as mean [lower, upper] endpoints rather than symmetric
half-widths. They are pointwise approximate percentile intervals over whole
synthetic trials; bounded endpoints alone do not guarantee nominal coverage.
The sidecar separately records Monte Carlo standard errors.

## Validation status — read this carefully

iTrace is **algorithmically verified against synthetic ground truth (now
including a 3-D forward-model closed loop that checks the estimator inverts the
forward model under shared idealizing assumptions). It is not yet validated
against real eye-tracking data or a reference eye-tracker.** These are different
claims and the distinction matters:

- **What is verified.** Each estimation algorithm recovers, within a stated
  tolerance, the parameters of signals generated by a known forward model — a
  minimum-jerk saccade of known amplitude/direction, an embedded microsaccade, a
  sinusoidal pupil trace with a NaN blink, and a full 3-D-eye → projection →
  recovery loop (internal-consistency gaze residual 0.16°, conditional on its scene).
  Independently-formulated implementations cross-check the detectors
  (`tests/fixtures/reference_impl.py`) and the geometry (`eyemodel`'s perspective
  projection vs the arcsine estimator), plus pure tests for binocular landmark
  diagnostics, eye-crop pupil segmentation, calibration sessions, guided
  empirical-session reports, and externally supplied event benchmarks. No mocks.
  Current test count and coverage are recorded in
  [`docs/verification_metrics.json`](docs/verification_metrics.json).
- **What is NOT yet established.** No comparison against a reference eye-tracker
  or a public webcam gaze dataset (e.g. MPIIGaze, GazeCapture) on real frames;
  no human-subject data; the physical hardware path (`capture.WebcamSource`'s
  live OpenCV frame grab + MediaPipe landmark inference) is probed only as an
  environment-dependent smoke test, not as device validation. The 3-D loop checks the
  landmark→gaze *mathematics* on synthetic landmarks, not camera frames, and is
  blind to every idealization the forward model and estimator share (see the
  assumption table above) — so real-world error sources (lens distortion, corneal
  refraction, kappa angle, lighting, motion blur, MediaPipe jitter/bias, the
  pupillary light reflex, head-pose/calibration confounds) remain uncharacterised.

The synthetic suite (and the closed loop) prove the NumPy/SciPy mathematics is
correct; they do not, by themselves, establish that iTrace tracks real eyes
accurately. Treat iTrace today as a **well-tested reference implementation of the
estimation algorithms**, and add a reference-device or public-dataset comparison
before reporting device-level accuracy. The ideal state, the criteria, and the
verbatim verification evidence (including this disclosure) live in
[`ISA.md`](docs/ISA.md).

Current gate metrics are recorded in
[`docs/verification_metrics.json`](docs/verification_metrics.json) and hydrated
into the rendered manuscript. Future public-dataset, reference-device,
detector-benchmark, and release protocol scaffolds are documented in
[`docs/VALIDATION_PROTOCOLS.md`](docs/VALIDATION_PROTOCOLS.md). The
claim/figure/method evidence map is machine-readable in
[`docs/TRACEABILITY_MATRIX.json`](docs/TRACEABILITY_MATRIX.json): each public
validation claim and manuscript figure names the tested Python method, backing
test file, generated evidence artifact, and boundary that prevents synthetic
verification from being misread as device validation. The publication-figure
provenance manifest in [`docs/figure_manifest.json`](docs/figure_manifest.json)
adds source paths, byte counts, SHA-256 hashes, dimensions, and nonblank
pixel-variance checks for generated figure artifacts.

## Status

The development version is v2026.12.31 (planned). The latest archived software
is [v0.5.0](docs/releases/v0.5.0.md). See the [archived citation and deposit
metadata](docs/releases/v0.5.0/README.md) when citing that software.
Historical gate metrics live in [`docs/verification_metrics.json`](docs/verification_metrics.json):
tests, coverage, `ruff`, `ruff format`, `mypy --strict`, lockfile, and render
evidence are kept in that ledger. License and citation metadata are recorded in
[`LICENSE`](LICENSE) and [`CITATION.cff`](CITATION.cff).
Upcoming minor, medium, and large improvements are tracked in
[`TODO.md`](docs/TODO.md).
