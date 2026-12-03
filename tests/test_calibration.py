"""Gaze calibration and quality-summary tests."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
import pytest

from itrace.calibration import (
    AffineCalibration,
    PolynomialCalibration,
    calibration_error,
    robust_gaze_quality,
)
from itrace.types import GazeStream, GazeYAxis

FIXTURES = Path(__file__).parent / "fixtures" / "calibration"


def test_affine_calibration_recovers_known_transform() -> None:
    raw_x = np.array([-2.0, 0.0, 2.0, -2.0, 2.0], dtype=np.float64)
    raw_y = np.array([-1.0, 0.0, 1.0, 2.0, -2.0], dtype=np.float64)
    target_x = 1.5 * raw_x - 0.25 * raw_y + 3.0
    target_y = 0.5 * raw_x + 2.0 * raw_y - 1.0

    cal = AffineCalibration.fit(raw_x, raw_y, target_x, target_y)
    corrected = cal.apply(raw_x, raw_y)

    assert np.allclose(corrected[0], target_x)
    assert np.allclose(corrected[1], target_y)
    assert cal.n_points == raw_x.size
    assert cal.rms_error_deg < 1e-9


def test_affine_calibration_applies_to_gaze_stream() -> None:
    raw = GazeStream(
        t=np.array([0.0, 0.1, 0.2]),
        x=np.array([0.0, 1.0, 2.0]),
        y=np.array([2.0, 1.0, 0.0]),
    )
    cal = AffineCalibration.fit(raw.x, raw.y, raw.x + 10.0, raw.y - 5.0)

    corrected = cal.apply_stream(raw)

    assert isinstance(corrected, GazeStream)
    assert corrected.y_axis is GazeYAxis.DOWN
    assert np.allclose(corrected.t, raw.t)
    assert np.allclose(corrected.x, raw.x + 10.0)
    assert np.allclose(corrected.y, raw.y - 5.0)
    upward = cal.apply_stream(raw, target_y_axis=GazeYAxis.UP)
    assert upward.y_axis is GazeYAxis.UP
    np.testing.assert_array_equal(upward.y, corrected.y)


def test_affine_calibration_rejects_underdetermined_or_bad_inputs() -> None:
    with pytest.raises(ValueError, match="at least 3"):
        AffineCalibration.fit([0.0, 1.0], [0.0, 1.0], [0.0, 1.0], [0.0, 1.0])
    with pytest.raises(ValueError, match="equal-length"):
        AffineCalibration.fit([0.0, 1.0, 2.0], [0.0, 1.0], [0.0, 1.0], [0.0, 1.0])
    with pytest.raises(ValueError, match="finite"):
        AffineCalibration.fit([0.0, 1.0, np.nan], [0.0, 1.0, 2.0], [0.0, 1.0, 2.0], [0.0, 1.0, 2.0])


def test_calibration_error_reports_rms_and_percentiles() -> None:
    raw_x = np.array([0.0, 1.0, 2.0])
    raw_y = np.array([0.0, 0.0, 0.0])
    target_x = np.array([0.0, 2.0, 4.0])
    target_y = np.array([0.0, 0.0, 0.0])
    cal = AffineCalibration.fit(raw_x, raw_y, target_x, target_y)

    err = calibration_error(cal, raw_x, raw_y, target_x + 1.0, target_y)

    assert err["n_points"] == 3.0
    assert err["rms_error_deg"] == pytest.approx(1.0)
    assert err["p95_error_deg"] == pytest.approx(1.0)


def test_calibrated_vs_uncalibrated_fixture_matches_expected_json() -> None:
    rows = list(csv.DictReader((FIXTURES / "calibrated_vs_uncalibrated_points.csv").open()))
    raw_x = [float(row["raw_x"]) for row in rows]
    raw_y = [float(row["raw_y"]) for row in rows]
    target_x = [float(row["target_x"]) for row in rows]
    target_y = [float(row["target_y"]) for row in rows]

    calibration = AffineCalibration.fit(raw_x, raw_y, target_x, target_y)
    error = calibration_error(calibration, raw_x, raw_y, target_x, target_y)
    uncalibrated_error = np.hypot(
        np.asarray(raw_x, dtype=np.float64) - np.asarray(target_x, dtype=np.float64),
        np.asarray(raw_y, dtype=np.float64) - np.asarray(target_y, dtype=np.float64),
    )
    expected = json.loads((FIXTURES / "expected_calibration_error.json").read_text())

    assert float(np.sqrt(np.mean(uncalibrated_error**2))) > 1.5
    for key, value in expected.items():
        assert error[key] == pytest.approx(value)


def test_robust_gaze_quality_summarizes_dropouts_jitter_and_gaps() -> None:
    stream = GazeStream(
        t=np.array([0.0, 0.01, 0.02, 0.08, 0.09, 0.10]),
        x=np.array([0.0, 0.1, np.nan, 0.4, 0.5, 0.6]),
        y=np.array([0.0, 0.1, 0.2, 0.4, np.inf, 0.6]),
    )

    summary = robust_gaze_quality(stream)

    assert summary["n_samples"] == 6.0
    assert summary["valid_sample_fraction"] == pytest.approx(4 / 6)
    assert summary["dropout_fraction"] == pytest.approx(2 / 6)
    assert summary["median_dt_s"] == pytest.approx(0.01)
    assert summary["longest_gap_s"] == pytest.approx(0.06)
    assert summary["large_gap_count"] == 1.0
    assert summary["sampling_jitter_s"] > 0.0


def test_polynomial_calibration_recovers_quadratic_transform() -> None:
    # True mapping with quadratic & interaction terms
    # target_x = 1.0 + 2.0*x - 0.5*y + 0.1*x^2 + 0.05*x*y - 0.08*y^2
    # target_y = -0.5 + 0.2*x + 1.8*y - 0.03*x^2 + 0.04*x*y + 0.06*y^2
    grid_x, grid_y = np.meshgrid(np.linspace(-10, 10, 5), np.linspace(-10, 10, 5))
    rx = grid_x.ravel()
    ry = grid_y.ravel()
    tx = 1.0 + 2.0 * rx - 0.5 * ry + 0.1 * rx**2 + 0.05 * rx * ry - 0.08 * ry**2
    ty = -0.5 + 0.2 * rx + 1.8 * ry - 0.03 * rx**2 + 0.04 * rx * ry + 0.06 * ry**2

    cal = PolynomialCalibration.fit(rx, ry, tx, ty, ridge=0.0)
    assert cal.n_points == len(rx)
    assert cal.rms_error_deg < 1e-6

    px, py = cal.apply(rx, ry)
    np.testing.assert_allclose(px, tx, atol=1e-5)
    np.testing.assert_allclose(py, ty, atol=1e-5)

    stream = GazeStream(t=np.linspace(0, 1, len(rx)), x=rx, y=ry)
    cal_stream = cal.apply_stream(stream)
    np.testing.assert_allclose(cal_stream.x, tx, atol=1e-5)
    np.testing.assert_allclose(cal_stream.y, ty, atol=1e-5)

    err = calibration_error(cal, rx, ry, tx, ty)
    assert err["rms_error_deg"] < 1e-5
    assert cal.to_dict()["model_type"] == "polynomial"


def test_polynomial_calibration_edge_cases() -> None:
    # NaN/Inf rejection, negative ridge
    with pytest.raises(ValueError, match="finite"):
        PolynomialCalibration.fit(
            [np.nan, 1, 2, 3, 4, 5], [0, 1, 2, 3, 4, 5], [0, 1, 2, 3, 4, 5], [0, 1, 2, 3, 4, 5]
        )
    with pytest.raises(ValueError, match="finite"):
        PolynomialCalibration.fit(
            [0, 1, 2, 3, 4, 5], [0, 1, 2, 3, 4, 5], [np.nan, 1, 2, 3, 4, 5], [0, 1, 2, 3, 4, 5]
        )
    with pytest.raises(ValueError, match="ridge"):
        PolynomialCalibration.fit(
            [0, 1, 2, 3, 4, 5],
            [0, 1, 2, 3, 4, 5],
            [0, 1, 2, 3, 4, 5],
            [0, 1, 2, 3, 4, 5],
            ridge=-1.0,
        )


def test_polynomial_calibration_rejects_underdetermined() -> None:
    with pytest.raises(ValueError, match="at least 6 points"):
        PolynomialCalibration.fit(
            [0.0, 1.0, 2.0], [0.0, 1.0, 2.0], [0.0, 1.0, 2.0], [0.0, 1.0, 2.0]
        )


def test_calibration_edge_branches() -> None:
    from itrace.calibration import _as_float_vector, _check_equal_lengths, interpolate_gaze_gaps

    # Test 1-D vector checking
    with pytest.raises(ValueError, match="1-D vector"):
        _as_float_vector("bad", np.zeros((2, 2)))  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="equal-length"):
        _check_equal_lengths(np.zeros(2), np.zeros(3))
    gaze = GazeStream(t=np.array([0.0, 1.0]), x=np.array([0.0, 1.0]), y=np.array([0.0, 1.0]))
    with pytest.raises(ValueError, match="non-negative"):
        interpolate_gaze_gaps(gaze, max_gap_s=-1.0)


def test_interpolate_gaze_gaps_fills_short_bounded_invalid_runs_only() -> None:
    from itrace.calibration import interpolate_gaze_gaps

    stream = GazeStream(
        t=np.array([0.0, 0.01, 0.02, 0.03, 0.20]),
        x=np.array([0.0, np.nan, 2.0, 3.0, np.nan]),
        y=np.array([0.0, np.nan, 2.0, 3.0, 4.0]),
        y_axis=GazeYAxis.UP,
    )

    filled = interpolate_gaze_gaps(stream, max_gap_s=0.02)

    assert filled.y_axis is GazeYAxis.UP
    assert np.isfinite(filled.x[1])
    assert filled.x[1] == pytest.approx(1.0)
    assert np.isnan(filled.x[-1])


def test_interpolate_gaze_gaps_rejects_long_bounded_gap() -> None:
    from itrace.calibration import interpolate_gaze_gaps

    stream = GazeStream(
        t=np.array([0.0, 0.01, 0.05, 0.10]),
        x=np.array([0.0, np.nan, np.nan, 10.0]),
        y=np.array([0.0, np.nan, np.nan, 0.0]),
    )

    with pytest.raises(ValueError, match="exceeds max_gap_s"):
        interpolate_gaze_gaps(stream, max_gap_s=0.02)
