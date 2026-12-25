"""Synthetic-domain validation and live diagnostics."""

from __future__ import annotations

import json

import numpy as np
import pytest

from itrace import io, validation
from itrace.config import DetectionConfig
from itrace.synthetic import SyntheticSessionSpec, synthetic_session


def test_synthetic_domain_validation_is_deterministic_and_truth_bounded() -> None:
    domain = validation.default_synthetic_domains()[0]

    first = validation.validate_synthetic_domain(domain, seed=12)
    second = validation.validate_synthetic_domain(domain, seed=12)

    assert first == second
    assert first["domain"] == "clean_desktop"
    assert first["n_truth_saccades"] == 7
    assert first["saccade_recovery"]["f1"] > 0.5
    assert first["pupil"]["truth_event_count"] == 3.0
    assert first["gaze"]["short_gap_interpolation_used"] == 0.0
    assert first["gaze"]["invalid_sample_drop_used"] == 0.0


def test_within_and_cross_domain_validation_summaries() -> None:
    domains = validation.default_synthetic_domains()[:2]

    suite = validation.synthetic_validation_suite(domains=domains, repetitions=2, first_seed=3)

    assert suite["kind"] == "synthetic_domain_validation"
    assert suite["domain_count"] == 2
    assert suite["truth_boundary"].startswith("Synthetic domains")
    assert suite["cross_domain"]["macro_saccade_f1"] > 0.0
    assert suite["cross_domain"]["stability_gap_f1"] >= 0.0
    for domain in suite["domains"]:
        assert domain["repetitions"] == 2
        assert domain["summary"]["saccade_f1"]["n"] == 2.0
        assert "peak_velocity_rmse_deg_s" in domain["summary"]


def test_validation_domain_registry_is_machine_readable() -> None:
    registry = validation.validation_domain_registry()

    assert set(registry) == {domain.name for domain in validation.default_synthetic_domains()}
    clean = registry["clean_desktop"]
    assert clean["label"] == "Clean desktop"
    assert clean["truth_boundary"] == "synthetic ground truth only"
    assert clean["spec"]["seed"] == 0
    assert clean["detection"]["method"] == "adaptive_ivt"


def test_acceptance_threshold_presets_keep_truth_boundaries_explicit() -> None:
    presets = validation.acceptance_threshold_presets()

    assert set(presets) == {"demo", "webcam_exploratory", "reference_device_comparison"}
    assert presets["demo"]["minimum_saccade_f1"] == 0.50
    assert presets["webcam_exploratory"]["minimum_saccade_f1"] is None
    assert presets["webcam_exploratory"]["requires_reference_truth"] is False
    assert presets["reference_device_comparison"]["requires_reference_truth"] is True
    assert "reference-device" in presets["reference_device_comparison"]["truth_boundary"]
    assert validation.acceptance_preset("demo") == presets["demo"]


def test_default_dropout_domain_validation_uses_safe_gap_interpolation() -> None:
    domain = validation.default_synthetic_domains()[-1]

    result = validation.within_domain_validation(domain, repetitions=5, first_seed=0)

    assert result["domain"] == "low_light_dropout"
    assert result["summary"]["saccade_f1"]["n"] == 5.0
    assert all(run["gaze"]["finite_sample_fraction"] < 1.0 for run in result["runs"])
    assert all(
        run["gaze"]["short_gap_interpolation_used"] == 1.0
        or run["gaze"]["invalid_sample_drop_used"] == 1.0
        for run in result["runs"]
    )


def test_live_recording_diagnostics_do_not_claim_reference_truth() -> None:
    gaze, pupil, _truth = synthetic_session(
        SyntheticSessionSpec(seed=5, n_saccades=3, duration_s=4.0, dropout_fraction=0.02)
    )
    report = {"n_saccades": 3, "duration_s": 4.0, "quality": {"detection_threshold_deg_s": 42.0}}

    diagnostics = validation.live_recording_diagnostics(gaze, pupil, report)

    assert diagnostics["truth_boundary"] == "no live reference truth"
    assert diagnostics["quality_index"] > 0.0
    assert diagnostics["sample_count"] == len(gaze)
    assert diagnostics["sampling_rate_hz"] > 0.0
    assert diagnostics["gaze_path_length_deg"] > 0.0


def test_synthetic_validation_cli_writes_json(tmp_path) -> None:
    from itrace import cli

    out = tmp_path / "validation.json"

    cli.synthetic_validation(out=out, repetitions=1, first_seed=9)

    payload = json.loads(out.read_text())
    assert payload["domain_count"] >= 4
    assert payload["cross_domain"]["worst_domain"]


def _no_detection_domain() -> validation.SyntheticDomain:
    return validation.SyntheticDomain(
        name="no-detection",
        label="no detection",
        spec=SyntheticSessionSpec(seed=0, n_saccades=7, duration_s=7.0),
        detection=DetectionConfig(method="ivt", velocity_threshold_deg_s=1e9, include_pso=False),
    )


def test_zero_match_validation_reports_unavailable_saccade_errors() -> None:
    result = validation.validate_synthetic_domain(_no_detection_domain())

    assert result["n_truth_saccades"] == 7
    assert result["n_detected_saccades"] == 0
    assert result["n_matched_saccades"] == 0
    assert result["saccade_error"] == {
        "amplitude_mae_deg": None,
        "amplitude_bias_deg": None,
        "direction_mae_deg": None,
        "peak_velocity_rmse_deg_s": None,
        "duration_mae_s": None,
    }


def test_all_unavailable_aggregate_reports_zero_n_and_null_statistics() -> None:
    result = validation.within_domain_validation(
        _no_detection_domain(), repetitions=2, first_seed=0
    )

    summary = result["summary"]["amplitude_mae_deg"]
    assert summary["n"] == 0.0
    assert summary["mean"] is None
    assert summary["std"] is None
    assert summary["ci_low"] is None
    assert summary["ci_high"] is None


def test_summary_block_excludes_unavailable_runs_and_keeps_numeric_zero() -> None:
    mixed = validation._summary_block([None, 0.0, None, 2.0])
    assert mixed["n"] == 2.0
    assert mixed["mean"] == pytest.approx(1.0)

    zero = validation._summary_block([0.0])
    assert zero["mean"] == 0.0
    assert zero["ci_low"] == 0.0

    unavailable = validation._summary_block([None, None])
    assert unavailable["n"] == 0.0
    assert unavailable["mean"] is None


def test_recording_validation_payload_edge_cases() -> None:
    from itrace.types import GazeStream, PupilStream
    from itrace.validation import recording_validation_payload

    # Empty / short gaze
    gaze = GazeStream(t=np.array([0.0, 0.033]), x=np.array([0.0, 0.0]), y=np.array([0.0, 0.0]))
    pupil = PupilStream(t=np.array([0.0, 0.033]), size=np.array([0.2, 0.2]))
    payload = recording_validation_payload(gaze, pupil)
    assert payload["n_samples"] == 2
    assert "warnings" in payload
    assert "errors" in payload


def test_validation_module_keeps_io_roundtrip_independent(tmp_path) -> None:
    gaze, _pupil, _truth = synthetic_session(SyntheticSessionSpec(seed=8, n_saccades=1))
    path = io.write_gaze_csv(gaze, tmp_path / "gaze.csv")
    loaded = io.read_gaze_csv(path)

    assert np.allclose(loaded.t, gaze.t)
    assert np.allclose(loaded.x, gaze.x, equal_nan=True)
