# Results: single-pilot empirical diagnostics {#sec:empirical-pilot}

> This review omits participant-derived values and figures. The [published manuscript](https://doi.org/10.5281/zenodo.23419306) provides the archived study context.

The live empirical workflow is included here as an **N=1, order-of-magnitude
case study**, not as a participant study or device validation claim. One local
webcam session records fixed-gaze, reading, and center/four-corner target trials;
the backend stores derived capture records, a protocol manifest, a target
schedule, and an experiment report; and the manuscript renderer reads only the
small summary JSON produced from that report. The current pilot source reports
**withheld in this review**. From that derived bundle, the renderer hydrates
the session metrics as follows: finite-gaze fraction
**withheld in this review**, sampling rate
**withheld in this review**, sampling-interval coefficient of variation
**withheld in this review**, maximum drift
**withheld in this review**, held-out target RMS
**withheld in this review**, and target acquisition latency
**withheld in this review**. The values are stored in
`docs/empirical_pilot_metrics.json`; when the pilot export is absent, the same
render path leaves each field explicitly unavailable rather than filling a
guessed value.

The development refresh retains the recorded empirical summary ledgers. The
local derived session exports are not bundled in this checkout, so regenerating
figures from those ledgers reproduces the recorded summary rather than a new
empirical acquisition or reanalysis of the original records.

![Historical participant-derived figure withheld from this synthetic-only review.](../../figures/empirical_pilot_summary-withheld.png){#fig:empirical-pilot width=100%}

For adding more data, the release path now uses
`docs/empirical_sessions_manifest.json` as an intake ledger. Each available
session must name the de-identified participant, device, session group,
replicate identifier, condition, protocol, consent scope, reference-evidence
type, and repo-relative derived report path; planned sessions can be listed
before their exports exist. A non-`none` reference-evidence type counts only
when the row also names a valid repo-relative `reference_artifact` JSON; for the
manual-annotation lane, that artifact stores sampled target-window judgments
over derived report/record files rather than raw video.

The v1 empirical release is intentionally scoped as a single-participant,
single-device, five-session diagnostic pilot, not as a device-validation study.
The generated `docs/empirical_sessions_summary.json` and
[@fig:empirical-sessions-summary] therefore treat participant/device counts as
scope metadata while using five available sessions, five replicate IDs, and the
two collected lighting conditions as the diagnostic readiness criteria. The
current ledger reports **withheld in this review** and is
**withheld in this review**. Under those checked-in diagnostic criteria,
the minimum additional collection needed for v1 is
**withheld in this review** additional session exports, with
**withheld in this review** additional current-v1
condition(s) required.

The stronger 12-session, three-condition, reference-backed validation plan is
preserved as future scope rather than counted as a current v1 blocker:
**withheld in this review**. Prompt-only replicates improve
within-participant/device operating-scale coverage, but device validation still
requires reference-device, public-dataset, or manual-annotation evidence backed
by a valid artifact.

![Historical participant-derived figure withheld from this synthetic-only review.](../../figures/empirical_sessions_summary-withheld.png){#fig:empirical-sessions-summary width=100%}

The pilot adds a different kind of evidence from the synthetic results. Synthetic
truth recovery and the 3-D closed loop test the estimator under known gaze,
events, and geometry ([@sec:results]; [@sec:closedloop]); the noise sweep then
shows how idealised landmark jitter propagates through the real estimator
([@sec:noiseresults]). The single local run instead contextualizes the scale of
one real session: finite capture, webcam sampling regularity, short-session drift,
prompted-target residuals, and UI/capture target acquisition latency. In that
interpretation, the finite-gaze fraction and sampling CV are capture-stability
checks, the drift value is a short-session stability check, the held-out RMS is a
prompted-target residual scale, and the latency is a coarse task/UI timing
quantity. None of these should be read as physiological saccade latency or
reference-device gaze accuracy.

The pilot therefore sanity-checks one local operating scale for synthetic data
generation without turning those variables into measured population parameters.
The comparison is deliberately coarse, and [@fig:synthetic-empirical-range-bridge]
renders the same comparison from a generated JSON sidecar so the visual and prose
share one evidence boundary:

: N=1 pilot scale compared with synthetic/model variables. {#tbl:empirical-synthetic-range}

| Pilot diagnostic | Hydrated value | Context | Range interpretation |
|---|---:|---|---|
| Finite gaze | withheld in this review | clean-session finite-sample examples; dropout domains | Supports the clean synthetic demos as plausible for a cooperative local run, while preserving low-light/dropout stress cases. |
| Sampling rate | withheld in this review | live-style sampling cadence and timestamp grid | Contextualizes webcam-rate synthetic/session examples near a consumer-camera cadence rather than the higher-rate ideal traces used for algorithmic recovery. |
| Sampling CV | withheld in this review | timestamp jitter in synthetic sessions | Gives an order-of-magnitude jitter target for live-style stress tests, separate from deterministic oracle traces. |
| Maximum drift | withheld in this review | head-drift and fixation-stability domains | Supports a low-drift baseline example; larger drift domains remain stress tests, not observed claims from this pilot. |
| Held-out target RMS | withheld in this review | prompted-target residual / calibration-bias scale | Contextualizes screen-prompt and calibration residual scale; it is not iid landmark noise, closed-loop residual, or gaze accuracy against a reference device. |
| Target acquisition latency | withheld in this review | target-schedule and UI/capture timing | Contextualizes task-response timing for the live protocol; it is not physiological saccade latency. |

![Historical participant-derived figure withheld from this synthetic-only review.](../../figures/synthetic_empirical_range_bridge-withheld.png){#fig:synthetic-empirical-range-bridge width=100%}

This comparison is intentionally asymmetric. The synthetic closed loop reports a
near-ideal residual because both truth and measurements are generated inside a
controlled model, while the N=1 pilot folds in calibration quality, user
compliance, webcam timing, landmark behaviour, screen geometry, and target
eccentricity. A much larger prompted-target RMS in
[@fig:synthetic-empirical-range-bridge] is
therefore not a contradiction of the synthetic validation; it is the practical
scale at which the package's live workflow operates before any reference tracker
is introduced. That makes the pilot useful for choosing realistic demo defaults,
stress-test ranges, and caveats, while leaving real-device validation to a future
public-dataset or reference-device study.
