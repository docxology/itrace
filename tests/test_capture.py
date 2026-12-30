"""Capture-orchestrator tests (ISC-43..45), with or without hardware deps."""

from __future__ import annotations

import base64
import csv
import os
import sys
import threading
import time
from contextlib import ExitStack, closing
from importlib.util import find_spec
from pathlib import Path

import numpy as np
import pytest

from itrace import capture, cli, experiments, io, pipeline, scene
from itrace.calibration import AffineCalibration
from itrace.capture import CaptureSample
from itrace.live.state import LiveState
from itrace.types import BinocularGazeSample, GazeSample, GazeYAxis, PupilUnit


def _landmarks_with_iris(offset_x: float) -> np.ndarray:
    """Build a (478, 3) normalised landmark array; right iris shifted by offset_x."""
    return _landmarks_with_per_eye_iris(offset_x, offset_x)


def _landmarks_with_per_eye_iris(right_offset_x: float, left_offset_x: float) -> np.ndarray:
    lm = np.full((478, 3), 0.5, dtype=np.float64)
    # right eye corners (33 outer, 133 inner) define the half-width
    lm[33] = (0.40, 0.50, 0.0)
    lm[133] = (0.50, 0.50, 0.0)
    lm[362] = (0.50, 0.50, 0.0)
    lm[263] = (0.60, 0.50, 0.0)
    eye_center_x = 0.45
    iris_offsets = [(0.0, 0.0), (0.01, 0.0), (-0.01, 0.0), (0.0, 0.01), (0.0, -0.01)]
    for idx, (dx, dy) in zip(capture.RIGHT_IRIS, iris_offsets, strict=True):
        lm[idx] = (eye_center_x + right_offset_x + dx, 0.50 + dy, 0.0)
    for idx, (dx, dy) in zip(capture.LEFT_IRIS, iris_offsets, strict=True):
        lm[idx] = (0.55 + left_offset_x + dx, 0.50 + dy, 0.0)
    return lm


def test_iris_landmarks_to_sample_returns_gaze() -> None:  # ISC-43
    sample = capture.iris_landmarks_to_sample(_landmarks_with_iris(0.0), t=0.1)
    assert isinstance(sample, GazeSample)
    assert sample.t == 0.1
    assert sample.x == pytest.approx(0.0, abs=1e-6)  # centred iris -> ~0 yaw


def test_iris_offset_monotonic_in_yaw() -> None:  # ISC-43
    left = capture.iris_landmarks_to_sample(_landmarks_with_iris(-0.02), t=0.0)
    center = capture.iris_landmarks_to_sample(_landmarks_with_iris(0.0), t=0.0)
    right = capture.iris_landmarks_to_sample(_landmarks_with_iris(0.02), t=0.0)
    assert left.x < center.x < right.x


def test_iris_landmarks_to_pupil_sample_is_relative_proxy() -> None:
    pupil = capture.iris_landmarks_to_pupil_sample(_landmarks_with_iris(0.0), t=0.2)
    assert pupil.t == 0.2
    assert pupil.unit is PupilUnit.RELATIVE
    assert pupil.size > 0.0


def test_iris_landmarks_to_binocular_sample_exposes_per_eye_diagnostics() -> None:
    sample = capture.iris_landmarks_to_binocular_sample(
        _landmarks_with_per_eye_iris(0.02, -0.01),
        t=0.25,
    )

    assert isinstance(sample, BinocularGazeSample)
    assert sample.t == sample.gaze.t == 0.25
    assert sample.right.eye == "right"
    assert sample.left.eye == "left"
    assert sample.right.yaw_deg > sample.left.yaw_deg
    assert sample.vergence_x_deg > 0.0
    assert sample.asymmetry_deg > 0.0
    assert sample.pupil_proxy_relative > 0.0


def test_landmarks_to_capture_sample_carries_quality() -> None:
    sample = capture.iris_landmarks_to_capture_sample(
        _landmarks_with_iris(0.0),
        t=0.3,
        frame_index=7,
        fps_estimate_hz=29.0,
    )
    assert isinstance(sample, CaptureSample)
    assert sample.frame_index == 7
    assert sample.gaze.t == sample.timestamp_s == 0.3
    assert sample.pupil is not None
    assert sample.quality["pupil_proxy_relative"] == 1.0


def test_eye_box_from_landmarks_bounds_both_eyes_and_clamps() -> None:
    box = capture.eye_box_from_landmarks(
        _landmarks_with_iris(0.0),
        frame_width=640,
        frame_height=480,
    )

    assert box.x >= 0
    assert box.y >= 0
    assert box.x + box.width <= 640
    assert box.y + box.height <= 480
    assert box.width > box.height
    assert box.width >= 128

    edge_landmarks = _landmarks_with_iris(0.0)
    edge_landmarks[:, 0] = np.clip(edge_landmarks[:, 0] - 0.45, 0.0, 1.0)
    edge_box = capture.eye_box_from_landmarks(
        edge_landmarks,
        frame_width=64,
        frame_height=48,
        padding_fraction=1.0,
    )
    assert edge_box.x == 0
    assert edge_box.width <= 64


def test_capture_samples_write_gaze_and_pupil_csv(tmp_path) -> None:
    samples = [
        capture.iris_landmarks_to_capture_sample(
            _landmarks_with_iris(offset),
            t=i / 30.0,
            frame_index=i,
        )
        for i, offset in enumerate((0.0, 0.01, 0.02))
    ]
    gaze_path = tmp_path / "gaze.csv"
    pupil_path = tmp_path / "pupil.csv"

    n = cli.write_capture_samples(samples, gaze_path, pupil_path)

    assert n == 3
    gaze = io.read_gaze_csv(gaze_path)
    pupil = io.read_pupil_csv(pupil_path)
    assert len(gaze) == 3
    assert gaze.y_axis is GazeYAxis.UP
    assert len(pupil) == 3
    assert pupil.unit is PupilUnit.RELATIVE


def test_capture_records_csv_includes_quality_and_timing(tmp_path) -> None:
    samples = [
        capture.iris_landmarks_to_capture_sample(
            _landmarks_with_iris(offset),
            t=0.1 + i / 30.0,
            frame_index=i,
            fps_estimate_hz=30.0,
        )
        for i, offset in enumerate((0.0, 0.01))
    ]
    records_path = tmp_path / "capture_records.csv"

    cli.write_capture_records_csv(samples, records_path)

    rows = list(csv.DictReader(records_path.open()))
    assert len(rows) == 2
    assert rows[0]["frame_index"] == "0"
    assert float(rows[0]["timestamp_s"]) == pytest.approx(0.1)
    assert "gaze_x_deg" in rows[0]
    assert rows[0]["pupil_unit"] == PupilUnit.RELATIVE.value
    assert rows[0]["quality_face_detected"] == "1.0"


@pytest.mark.parametrize(("pitch", "bearing"), [(8.0, 90.0), (-8.0, -90.0)])
def test_landmark_bearing_survives_csv_round_trips(
    tmp_path: Path, pitch: float, bearing: float
) -> None:
    spec = scene.EyeSceneSpec(
        fixations=(scene.Fixation3D(0.4, 0.0, 0.0), scene.Fixation3D(0.4, 0.0, pitch)),
        blinks_s=(),
    )
    simulated = scene.animate(spec)
    samples = [
        capture.iris_landmarks_to_capture_sample(frame, t=float(t), frame_index=i)
        for i, (t, frame) in enumerate(zip(simulated.t, simulated.landmarks, strict=True))
    ]
    assert samples[-1].gaze.y == pytest.approx(pitch, abs=0.2)
    assert all(sample.gaze.y_axis is GazeYAxis.UP for sample in samples)

    gaze, _ = capture.samples_to_streams(samples)
    gaze_path = tmp_path / "gaze.csv"
    cli.write_capture_samples(samples, gaze_path)
    records_path = capture.write_capture_records_csv(samples, tmp_path / "records.csv")
    records_gaze, _ = capture.samples_to_streams(experiments.read_capture_records_csv(records_path))
    assert gaze_path.read_text().splitlines()[0] == "t,x,y,y_axis"

    calibration = AffineCalibration((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), 3, 0.0)
    state = LiveState(output_dir=tmp_path / "export", samples=samples, calibration=calibration)
    calibrated = io.read_gaze_csv(state.export()["calibrated_gaze_csv"])
    recovered = scene.closed_loop(spec)
    assert recovered.report.saccades[0].direction_deg == pytest.approx(bearing)
    for stream in (
        gaze,
        io.read_gaze_csv(gaze_path),
        records_gaze,
        recovered.recovered_gaze,
        calibrated,
    ):
        assert stream.y_axis is GazeYAxis.UP
        np.testing.assert_allclose(stream.y, gaze.y, atol=1e-12)
        (event,) = pipeline.analyze_gaze(stream).saccades
        assert event.direction_deg == pytest.approx(bearing)

    legacy_path = tmp_path / "unlabelled.csv"
    legacy_path.write_text(
        "\n".join(row.rsplit(",", 1)[0] for row in gaze_path.read_text().splitlines()) + "\n"
    )
    unlabelled = io.read_gaze_csv(legacy_path)
    assert unlabelled.y_axis is GazeYAxis.DOWN
    np.testing.assert_allclose(unlabelled.y, gaze.y, atol=1e-12)
    (legacy_event,) = pipeline.analyze_gaze(unlabelled).saccades
    assert legacy_event.direction_deg == pytest.approx(-bearing)


def test_capture_stream_requires_one_axis_for_finite_vertical_samples() -> None:
    missing = CaptureSample(0, 0.0, GazeSample(0.0, np.nan, np.nan))
    up = CaptureSample(1, 0.1, GazeSample(0.1, 0.0, 1.0, y_axis=GazeYAxis.UP))
    down = CaptureSample(2, 0.2, GazeSample(0.2, 0.0, -1.0))
    stream, _ = capture.samples_to_streams([missing, up])
    assert stream.y_axis is GazeYAxis.UP
    assert np.isnan(stream.y[0])
    with pytest.raises(ValueError, match="one vertical axis"):
        capture.samples_to_streams([up, down])


def test_iris_landmarks_no_mediapipe_imported() -> None:  # ISC-43/ISC-6
    capture.iris_landmarks_to_sample(_landmarks_with_iris(0.0), t=0.0)
    assert "mediapipe" not in sys.modules
    assert "cv2" not in sys.modules


def test_iris_landmarks_rejects_bad_shape_and_nonfinite() -> None:
    with pytest.raises(ValueError, match="N, >=2"):
        capture.iris_landmarks_to_sample(np.zeros((478, 1)), t=0.0)
    bad = _landmarks_with_iris(0.0)
    bad[0, 0] = np.nan
    with pytest.raises(ValueError, match="non-finite"):
        capture.iris_landmarks_to_sample(bad, t=0.0)


def test_webcam_source_checks_dependencies_before_camera_access() -> None:  # ISC-44
    if find_spec("cv2") is None or find_spec("mediapipe") is None:
        with pytest.raises(RuntimeError, match="uv sync --extra capture"):
            capture.WebcamSource()
        return

    _, mp = capture._require_capture_deps()
    mesh = getattr(getattr(mp, "solutions", None), "face_mesh", None)
    if not os.environ.get("ITRACE_FACE_LANDMARKER_MODEL") and not hasattr(mesh, "FaceMesh"):
        with pytest.raises(RuntimeError, match="ITRACE_FACE_LANDMARKER_MODEL"):
            capture.WebcamSource()
    else:
        assert isinstance(capture.WebcamSource(), capture.CaptureBackend)


def test_video_timestamps_advance_on_submillisecond_frames() -> None:
    times = []
    previous = -1
    for elapsed in (0.0, 0.0002, 0.0009, 0.0337):
        previous = capture._video_timestamp_ms(elapsed, previous)
        times.append(previous)
    assert times == [0, 1, 2, 33]


@pytest.mark.parametrize(
    "name",
    [
        r"\\host\share\face.task",
        r"\\?\UNC\host\share\face.task",
        "//host/share/face.task",
        r"/\host/share/face.task",
        r"\/host\share\face.task",
        "smb://host/share/face.task",
        "https://host/face.task",
        "file://host/share/face.task",
        "file:/face.task",
    ],
)
def test_network_model_names_are_rejected_lexically(name: str) -> None:
    with pytest.raises(RuntimeError, match="ITRACE_FACE_LANDMARKER_MODEL") as exc:
        capture._local_model_path(name)
    assert name not in str(exc.value)


@pytest.mark.parametrize("name", ["models/face.task", "/models/face.task", r"C:\models\face.task"])
def test_local_model_names_are_preserved(name: str) -> None:
    assert capture._local_model_path(name) == Path(name)


class _AnnotatedStream(capture.WebcamSource):
    """Replay three synthetic images with precomputed geometry and a missing first face."""

    def __post_init__(self) -> None:
        self._model_path = None
        self.images = [np.full((64, 96, 3), shade, dtype=np.uint8) for shade in (0, 100, 200)]
        self.annotations = {
            id(self.images[0]): None,
            id(self.images[1]): _landmarks_with_iris(0.0),
            id(self.images[2]): _landmarks_with_iris(0.01),
        }
        self.stop_on_second_read: threading.Event | None = None
        self.released: list[str] = []
        self.reads: list[float] = []
        self.detections: list[tuple[float, float]] = []

    def _iter_webcam_frames(self, max_frames: int | None = None):
        # Keep a strong reference so garbage collection cannot mask a missing close().
        self.native_stream = super()._iter_webcam_frames(max_frames)
        return self.native_stream

    def _open_detector(self, resources: ExitStack):
        resources.callback(self.released.append, "detector")

        def detect(frame: np.ndarray, elapsed: float) -> np.ndarray | None:
            self.detections.append((elapsed, time.monotonic()))
            return self.annotations[id(frame)]

        return detect

    def _open_camera(self, resources: ExitStack):
        resources.callback(self.released.append, "camera")
        frames = iter(self.images)

        def read() -> tuple[bool, np.ndarray]:
            frame = next(frames)
            if self.stop_on_second_read is not None and len(self.reads) == 1:
                self.stop_on_second_read.set()
            self.reads.append(time.monotonic())
            return True, frame

        return read


@pytest.mark.parametrize("origin", [None, 0.0])
@pytest.mark.parametrize("stop_during_read", [False, True])
def test_synthetic_stream_keeps_native_clock_and_frame_ownership(
    origin: float | None, stop_during_read: bool
) -> None:
    stopped = threading.Event()
    source = _AnnotatedStream(timestamp_origin_s=origin, _stop_requested=stopped.is_set)
    if stop_during_read:
        source.stop_on_second_read = stopped
    before = time.monotonic()
    with closing(source.frames()) as stream:
        sample = next(stream)
        assert sample.frame_index == 1  # Missing faces still count as native frames.
        elapsed, detected = source.detections[1]
        assert 0 <= elapsed <= detected - before
        assert sample.timestamp_s == sample.gaze.t
        if origin is None:
            assert sample.timestamp_s == elapsed
        else:
            assert source.reads[1] <= sample.timestamp_s <= detected
        assert not source.released
        if stop_during_read:
            assert next(stream, None) is None
    assert len(source.reads) == len(source.detections) == 2
    assert source.released == ["camera", "detector"]


def test_synthetic_live_stream_retains_missing_face_and_closes_early() -> None:
    source = _AnnotatedStream(_cv2=pytest.importorskip("cv2"), timestamp_origin_s=0.0)
    with closing(source.live_frames()) as stream:
        missing, seen = next(stream), next(stream)
        assert missing.capture.frame_index == 0
        assert missing.capture.quality["face_detected"] == 0.0
        assert np.isnan(missing.capture.gaze.x)
        assert seen.capture.frame_index == 1
        assert seen.capture.quality["face_detected"] == 1.0
        for index, frame in enumerate((missing, seen)):
            assert source.reads[index] <= frame.capture.timestamp_s <= source.detections[index][1]
            assert frame.eye_crop_jpeg.startswith("data:image/jpeg;base64,")
        assert not source.released
    assert len(source.reads) == 2
    assert source.released == ["camera", "detector"]


def test_tasks_model_errors_hide_local_paths(tmp_path: Path) -> None:
    mp = pytest.importorskip("mediapipe")
    if not hasattr(getattr(getattr(mp, "tasks", None), "vision", None), "FaceLandmarker"):
        pytest.skip("Tasks FaceLandmarker is unavailable on this legacy installation")
    model = tmp_path / "invalid.task"
    for path in (model, tmp_path):
        with pytest.raises(RuntimeError, match="ITRACE_FACE_LANDMARKER_MODEL") as exc:
            capture._face_model_path(mp, str(path))
        assert str(tmp_path) not in str(exc.value)

    model.write_bytes(b"invalid task bundle")
    assert capture._face_model_path(mp, str(model)) == model
    with (
        pytest.raises(RuntimeError, match="ITRACE_FACE_LANDMARKER_MODEL") as exc,
        capture._face_detector(mp, model),
    ):
        pytest.fail("An invalid model must fail before opening a camera")
    assert str(tmp_path) not in str(exc.value)


def test_tasks_normalized_coordinates_preserve_iris_order() -> None:
    containers = pytest.importorskip("mediapipe.tasks.python.components.containers")
    expected = _landmarks_with_per_eye_iris(0.02, -0.01)
    points = [containers.NormalizedLandmark(x=x, y=y, z=z) for x, y, z in expected]
    landmarks = capture._face_coordinates(points)
    np.testing.assert_array_equal(landmarks, expected, strict=True)
    with pytest.raises(RuntimeError, match="iris"):
        capture._face_coordinates(points[:468])


def test_tasks_face_landmarker_headless() -> None:
    """Exercise the configured Tasks model on synthetic RGB pixels only."""
    if not os.environ.get("ITRACE_FACE_LANDMARKER_MODEL"):
        pytest.skip("Supply ITRACE_FACE_LANDMARKER_MODEL for the offline model smoke test")
    pytest.importorskip("cv2")
    pytest.importorskip("mediapipe")
    source = capture.WebcamSource(timestamp_origin_s=0.0)
    assert source._model_path is not None
    assert str(source._model_path) not in repr(source)
    rgb = np.zeros((128, 128, 3), dtype=np.uint8)
    with capture._face_detector(source._mp_face, source._model_path) as detect:
        assert detect(rgb, 0.0) is None
        assert detect(rgb, 0.0002) is None
        assert detect(rgb, 0.033) is None


def test_legacy_face_mesh_headless() -> None:
    mp = pytest.importorskip("mediapipe")
    mesh = getattr(getattr(mp, "solutions", None), "face_mesh", None)
    if not hasattr(mesh, "FaceMesh"):
        pytest.skip("No legacy Face Mesh API installed")
    assert capture._face_model_path(mp, None) is None
    with capture._face_detector(mp, None) as detect:
        assert detect(np.zeros((128, 128, 3), dtype=np.uint8), 0.0) is None


def test_eye_crop_jpeg_round_trip() -> None:
    cv2 = pytest.importorskip("cv2")
    frame = np.zeros((40, 60, 3), dtype=np.uint8)
    frame[6:18, 5:25] = 255
    uri = capture.encode_eye_crop_jpeg_base64(
        frame,
        capture.EyeBox(x=5, y=6, width=20, height=12),
        cv2_module=cv2,
        jpeg_quality=90,
    )
    prefix = "data:image/jpeg;base64,"
    assert uri.startswith(prefix)
    data = np.frombuffer(base64.b64decode(uri.removeprefix(prefix)), dtype=np.uint8)
    decoded = cv2.imdecode(data, cv2.IMREAD_COLOR)
    np.testing.assert_array_equal(decoded, frame[6:18, 5:25])


def test_capture_exposes_frame_interface() -> None:  # ISC-45
    assert hasattr(capture.WebcamSource, "frames")
    assert callable(capture.iris_landmarks_to_sample)
    assert callable(capture.iris_landmarks_to_binocular_sample)
