"""Thin, optional webcam/MediaPipe capture orchestrator.

This is the only hardware-facing module. Two hard rules keep the rest of the
package CI-able:

1. **Lazy imports.** ``cv2`` / ``mediapipe`` are imported *inside* methods, never
   at module load, so ``import itrace.capture`` works with neither installed.
2. **Pure landmark math.** :func:`iris_landmarks_to_sample` turns an
   already-extracted array of normalised face landmarks into a
   :class:`~itrace.types.GazeSample` with no third-party dependency, so the
   landmark-to-gaze logic is fully unit-testable without a camera.

MediaPipe Face Mesh (refine_landmarks=True) iris indices default to
468-472 (right) and 473-477 (left); eye-corner indices 33/133 (right) and
362/263 (left) bound the horizontal extent for offset normalisation.
"""

from __future__ import annotations

import base64
import csv
import math
import os
import re
import time
from collections.abc import Callable, Generator, Iterable, Iterator, Sequence
from contextlib import ExitStack, closing, contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

import numpy as np
from numpy.typing import NDArray

from .geometry import iris_offset_to_gaze_angle
from .types import (
    BinocularGazeSample,
    EyeGazeDiagnostic,
    FloatArray,
    GazeSample,
    GazeStream,
    GazeYAxis,
    PupilSample,
    PupilStream,
    PupilUnit,
)

# MediaPipe Face Mesh canonical indices (refine_landmarks=True).
RIGHT_IRIS = (468, 469, 470, 471, 472)
LEFT_IRIS = (473, 474, 475, 476, 477)
RIGHT_EYE_CORNERS = (33, 133)  # outer, inner
LEFT_EYE_CORNERS = (362, 263)  # inner, outer
EYE_BOX_LANDMARKS = RIGHT_IRIS + LEFT_IRIS + RIGHT_EYE_CORNERS + LEFT_EYE_CORNERS


@dataclass(frozen=True, slots=True)
class EyeBox:
    """Pixel-space bounding box around both eyes in one camera frame."""

    x: int
    y: int
    width: int
    height: int

    def to_dict(self) -> dict[str, int]:
        """JSON-friendly representation used by the live HTML orchestrator."""
        return {"x": self.x, "y": self.y, "width": self.width, "height": self.height}


@dataclass(frozen=True, slots=True)
class CaptureSample:
    """One webcam-derived sample with gaze, optional pupil proxy and quality."""

    frame_index: int
    timestamp_s: float
    gaze: GazeSample
    pupil: PupilSample | None = None
    fps_estimate_hz: float = 0.0
    quality: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class LiveFrameSample:
    """Capture sample plus visual context for the live HTML orchestrator."""

    capture: CaptureSample
    frame_width: int
    frame_height: int
    eye_box: EyeBox
    eye_crop_jpeg: str


@runtime_checkable
class CaptureBackend(Protocol):
    """Minimal protocol for webcam, video-file, WebRTC, or synthetic backends."""

    def frames(self, max_frames: int | None = None) -> Iterable[CaptureSample]:
        """Yield analysis-ready capture samples."""
        ...

    def live_frames(self, max_frames: int | None = None) -> Iterable[LiveFrameSample]:
        """Yield capture samples plus eye-crop visual context."""
        ...


@contextmanager
def native_stderr(backend_logs: bool) -> Iterator[None]:
    """Optionally silence noisy native OpenCV/MediaPipe stderr diagnostics."""
    if backend_logs:
        yield
        return
    saved = os.dup(2)
    devnull = os.open(os.devnull, os.O_WRONLY)
    try:
        os.dup2(devnull, 2)
        yield
    finally:
        os.dup2(saved, 2)
        os.close(devnull)
        os.close(saved)


def samples_to_streams(samples: Sequence[CaptureSample]) -> tuple[GazeStream, PupilStream]:
    """Convert capture samples into aligned gaze and pupil streams."""
    axes = {sample.gaze.y_axis for sample in samples if math.isfinite(sample.gaze.y)}
    if len(axes) > 1:
        msg = "capture samples with finite gaze y must share one vertical axis"
        raise ValueError(msg)
    fallback_axis = samples[0].gaze.y_axis if len(samples) else GazeYAxis.DOWN
    gaze = GazeStream(
        t=np.array([sample.gaze.t for sample in samples], dtype=np.float64),
        x=np.array([sample.gaze.x for sample in samples], dtype=np.float64),
        y=np.array([sample.gaze.y for sample in samples], dtype=np.float64),
        y_axis=next(iter(axes), fallback_axis),
    )
    pupil_samples = [sample.pupil for sample in samples if sample.pupil is not None]
    pupil = PupilStream(
        t=np.array([sample.t for sample in pupil_samples], dtype=np.float64),
        size=np.array([sample.size for sample in pupil_samples], dtype=np.float64),
        unit=pupil_samples[0].unit if pupil_samples else PupilUnit.RELATIVE,
    )
    return gaze, pupil


def write_capture_records_csv(samples: Sequence[CaptureSample], out: Path) -> Path:
    """Write full capture records: frame, timing, gaze, pupil proxy, FPS, quality."""
    quality_keys = sorted({key for sample in samples for key in sample.quality})
    has_y_axis = any(sample.gaze.y_axis is GazeYAxis.UP for sample in samples)
    fieldnames = [
        "frame_index",
        "timestamp_s",
        "gaze_x_deg",
        "gaze_y_deg",
        "pupil_size",
        "pupil_unit",
        "fps_estimate_hz",
        *(["gaze_y_axis"] if has_y_axis else []),
        *[f"quality_{key}" for key in quality_keys],
    ]
    with out.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for sample in samples:
            row: dict[str, object] = {
                "frame_index": sample.frame_index,
                "timestamp_s": sample.timestamp_s,
                "gaze_x_deg": sample.gaze.x,
                "gaze_y_deg": sample.gaze.y,
                "pupil_size": sample.pupil.size if sample.pupil is not None else "",
                "pupil_unit": sample.pupil.unit.value if sample.pupil is not None else "",
                "fps_estimate_hz": sample.fps_estimate_hz,
            }
            if has_y_axis:
                row["gaze_y_axis"] = sample.gaze.y_axis.value
            row.update({f"quality_{key}": sample.quality.get(key, "") for key in quality_keys})
            writer.writerow(row)
    return out


@dataclass(frozen=True, slots=True)
class _WebcamFrame:
    """One camera frame with optional Face Mesh landmarks."""

    frame: FloatArray
    frame_index: int
    timestamp_s: float
    landmarks: FloatArray | None
    fps_estimate_hz: float


def _landmarks_array(landmarks: FloatArray | list[list[float]]) -> FloatArray:
    arr = np.asarray(landmarks, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[1] < 2:
        msg = "landmarks must be an (N, >=2) array of normalised coordinates"
        raise ValueError(msg)
    if not np.all(np.isfinite(arr)):
        msg = "landmarks contain non-finite values"
        raise ValueError(msg)
    return arr


def eye_box_from_landmarks(
    landmarks: FloatArray | list[list[float]],
    *,
    frame_width: int,
    frame_height: int,
    padding_fraction: float = 0.70,
    min_padding_px: int = 12,
    indices: tuple[int, ...] = EYE_BOX_LANDMARKS,
) -> EyeBox:
    """Return a clamped pixel-space box around both eyes from normalised landmarks."""
    if frame_width <= 0 or frame_height <= 0:
        msg = "frame_width and frame_height must be positive"
        raise ValueError(msg)
    if padding_fraction < 0.0:
        msg = "padding_fraction must be non-negative"
        raise ValueError(msg)
    arr = _landmarks_array(landmarks)
    points = arr[list(indices), :2]
    xs = points[:, 0] * frame_width
    ys = points[:, 1] * frame_height
    x_min, x_max = float(np.min(xs)), float(np.max(xs))
    y_min, y_max = float(np.min(ys)), float(np.max(ys))
    span_x = max(x_max - x_min, 1.0)
    span_y = max(y_max - y_min, 1.0)
    pad_x = max(span_x * padding_fraction, float(min_padding_px))
    pad_y = max(span_y * padding_fraction, float(min_padding_px))

    x0 = max(int(np.floor(x_min - pad_x)), 0)
    y0 = max(int(np.floor(y_min - pad_y)), 0)
    x1 = min(int(np.ceil(x_max + pad_x)), frame_width)
    y1 = min(int(np.ceil(y_max + pad_y)), frame_height)
    if x1 <= x0:
        x1 = min(x0 + 1, frame_width)
    if y1 <= y0:
        y1 = min(y0 + 1, frame_height)
    return EyeBox(x=x0, y=y0, width=x1 - x0, height=y1 - y0)


def crop_frame_to_eye_box(frame: FloatArray, eye_box: EyeBox) -> FloatArray:
    """Crop a frame to an :class:`EyeBox`, validating bounds and dimensions."""
    arr = np.asarray(frame)
    if arr.ndim not in {2, 3}:
        msg = "frame must be a 2-D or 3-D image array"
        raise ValueError(msg)
    h, w = int(arr.shape[0]), int(arr.shape[1])
    if eye_box.x < 0 or eye_box.y < 0 or eye_box.width <= 0 or eye_box.height <= 0:
        msg = "eye_box must have non-negative origin and positive size"
        raise ValueError(msg)
    x1 = min(eye_box.x + eye_box.width, w)
    y1 = min(eye_box.y + eye_box.height, h)
    if eye_box.x >= x1 or eye_box.y >= y1:
        msg = "eye_box lies outside frame"
        raise ValueError(msg)
    return arr[eye_box.y : y1, eye_box.x : x1]


def encode_eye_crop_jpeg_base64(
    frame: FloatArray,
    eye_box: EyeBox,
    *,
    cv2_module: Any | None = None,
    jpeg_quality: int = 85,
) -> str:
    """JPEG-encode an eye crop as a browser-ready data URI."""
    if not 1 <= jpeg_quality <= 100:
        msg = "jpeg_quality must be in [1, 100]"
        raise ValueError(msg)
    cv2 = cv2_module if cv2_module is not None else _require_cv2()
    crop = crop_frame_to_eye_box(frame, eye_box)
    ok, encoded = cv2.imencode(
        ".jpg",
        crop,
        [int(cv2.IMWRITE_JPEG_QUALITY), int(jpeg_quality)],
    )
    if not ok:
        msg = "failed to JPEG-encode eye crop"
        raise RuntimeError(msg)
    payload = base64.b64encode(bytes(encoded)).decode("ascii")
    return f"data:image/jpeg;base64,{payload}"


def _default_eye_box(frame_width: int, frame_height: int) -> EyeBox:
    """Return a stable face-missing crop area where eyes usually appear."""
    width = max(1, round(frame_width * 0.72))
    height = max(1, round(frame_height * 0.34))
    return EyeBox(
        x=max(0, (frame_width - width) // 2),
        y=max(0, round(frame_height * 0.20)),
        width=min(width, frame_width),
        height=min(height, frame_height),
    )


def _eye_gaze(
    landmarks: FloatArray,
    iris_idx: tuple[int, ...],
    corner_idx: tuple[int, int],
    max_angle_deg: float,
) -> tuple[float, float]:
    """Return (yaw_deg, pitch_deg) for one eye from normalised landmarks."""
    diagnostic = _eye_diagnostic(
        landmarks,
        iris_idx,
        corner_idx,
        max_angle_deg,
        eye="eye",
    )
    return diagnostic.yaw_deg, diagnostic.pitch_deg


def _eye_diagnostic(
    landmarks: FloatArray,
    iris_idx: tuple[int, ...],
    corner_idx: tuple[int, int],
    max_angle_deg: float,
    *,
    eye: str,
) -> EyeGazeDiagnostic:
    """Return one eye's gaze and quality-relevant landmark diagnostics."""
    iris = landmarks[list(iris_idx)]
    iris_center = iris.mean(axis=0)
    c0 = landmarks[corner_idx[0]]
    c1 = landmarks[corner_idx[1]]
    eye_center = (c0 + c1) / 2.0
    half_width = np.linalg.norm(c1[:2] - c0[:2]) / 2.0
    if half_width <= 0:
        msg = "degenerate eye width; corner landmarks coincide"
        raise ValueError(msg)
    offset_x = (iris_center[0] - eye_center[0]) / half_width
    offset_y = (iris_center[1] - eye_center[1]) / half_width
    yaw = float(iris_offset_to_gaze_angle(offset_x, max_angle_deg))
    # Convert downward-positive image coordinates to upward-positive pitch.
    pitch = float(-iris_offset_to_gaze_angle(offset_y, max_angle_deg))
    radius = float(np.mean(np.linalg.norm(iris[:, :2] - iris_center[:2], axis=1)))
    return EyeGazeDiagnostic(
        eye=eye,
        yaw_deg=yaw,
        pitch_deg=pitch,
        iris_offset_x=float(offset_x),
        iris_offset_y=float(offset_y),
        pupil_proxy_relative=float(radius / half_width),
    )


def iris_landmarks_to_sample(
    landmarks: FloatArray | list[list[float]],
    t: float,
    *,
    max_angle_deg: float = 25.0,
    right_iris: tuple[int, ...] = RIGHT_IRIS,
    left_iris: tuple[int, ...] = LEFT_IRIS,
    right_corners: tuple[int, int] = RIGHT_EYE_CORNERS,
    left_corners: tuple[int, int] = LEFT_EYE_CORNERS,
) -> GazeSample:
    """Convert one frame's normalised face landmarks to a gaze sample (deg).

    ``landmarks`` is an ``(N, 2)`` or ``(N, 3)`` array of normalised coordinates
    (MediaPipe convention). The binocular gaze is the mean of the two eyes'
    estimates. No MediaPipe import occurs here -- the array is plain floats.
    """
    arr = _landmarks_array(landmarks)
    ryaw, rpitch = _eye_gaze(arr, right_iris, right_corners, max_angle_deg)
    lyaw, lpitch = _eye_gaze(arr, left_iris, left_corners, max_angle_deg)
    return GazeSample(t=t, x=(ryaw + lyaw) / 2.0, y=(rpitch + lpitch) / 2.0, y_axis=GazeYAxis.UP)


def iris_landmarks_to_binocular_sample(
    landmarks: FloatArray | list[list[float]],
    t: float,
    *,
    max_angle_deg: float = 25.0,
    right_iris: tuple[int, ...] = RIGHT_IRIS,
    left_iris: tuple[int, ...] = LEFT_IRIS,
    right_corners: tuple[int, int] = RIGHT_EYE_CORNERS,
    left_corners: tuple[int, int] = LEFT_EYE_CORNERS,
) -> BinocularGazeSample:
    """Convert landmarks to binocular gaze plus per-eye diagnostics.

    The binocular estimate remains the mean of the left and right eye estimates,
    while ``vergence_x_deg`` and ``vertical_disparity_deg`` expose disagreement
    that callers can use as a quality/confidence signal. This is still purely
    landmark-based and makes no device-validation claim.
    """
    arr = _landmarks_array(landmarks)
    right = _eye_diagnostic(arr, right_iris, right_corners, max_angle_deg, eye="right")
    left = _eye_diagnostic(arr, left_iris, left_corners, max_angle_deg, eye="left")
    gaze = GazeSample(
        t=t,
        x=(right.yaw_deg + left.yaw_deg) / 2.0,
        y=(right.pitch_deg + left.pitch_deg) / 2.0,
        y_axis=GazeYAxis.UP,
    )
    vergence_x = right.yaw_deg - left.yaw_deg
    vertical_disparity = right.pitch_deg - left.pitch_deg
    return BinocularGazeSample(
        t=t,
        gaze=gaze,
        right=right,
        left=left,
        vergence_x_deg=vergence_x,
        vertical_disparity_deg=vertical_disparity,
        asymmetry_deg=float(np.hypot(vergence_x, vertical_disparity)),
        pupil_proxy_relative=(right.pupil_proxy_relative + left.pupil_proxy_relative) / 2.0,
    )


def _iris_radius_over_half_width(
    landmarks: FloatArray,
    iris_idx: tuple[int, ...],
    corner_idx: tuple[int, int],
) -> float:
    iris = landmarks[list(iris_idx)]
    center = iris.mean(axis=0)
    c0 = landmarks[corner_idx[0]]
    c1 = landmarks[corner_idx[1]]
    half_width = float(np.linalg.norm(c1[:2] - c0[:2]) / 2.0)
    if half_width <= 0.0:
        msg = "degenerate eye width; corner landmarks coincide"
        raise ValueError(msg)
    radius = float(np.mean(np.linalg.norm(iris[:, :2] - center[:2], axis=1)))
    return radius / half_width


def iris_landmarks_to_pupil_sample(
    landmarks: FloatArray | list[list[float]],
    t: float,
    *,
    right_iris: tuple[int, ...] = RIGHT_IRIS,
    left_iris: tuple[int, ...] = LEFT_IRIS,
    right_corners: tuple[int, int] = RIGHT_EYE_CORNERS,
    left_corners: tuple[int, int] = LEFT_EYE_CORNERS,
) -> PupilSample:
    """Return a relative webcam pupil/iris proxy from MediaPipe iris geometry.

    MediaPipe Face Mesh does not provide calibrated millimetres or a true pupil
    boundary. This proxy is the mean iris-landmark radius divided by eye
    half-width, so callers must treat it as relative and camera-dependent.
    """
    arr = _landmarks_array(landmarks)
    right = _iris_radius_over_half_width(arr, right_iris, right_corners)
    left = _iris_radius_over_half_width(arr, left_iris, left_corners)
    return PupilSample(t=t, size=(right + left) / 2.0, unit=PupilUnit.RELATIVE)


def iris_landmarks_to_capture_sample(
    landmarks: FloatArray | list[list[float]],
    *,
    t: float,
    frame_index: int,
    fps_estimate_hz: float = 0.0,
    max_angle_deg: float = 25.0,
) -> CaptureSample:
    """Convert one frame's landmarks into a timestamped capture sample."""
    gaze = iris_landmarks_to_sample(landmarks, t=t, max_angle_deg=max_angle_deg)
    pupil = iris_landmarks_to_pupil_sample(landmarks, t=t)
    return CaptureSample(
        frame_index=frame_index,
        timestamp_s=t,
        gaze=gaze,
        pupil=pupil,
        fps_estimate_hz=fps_estimate_hz,
        quality={
            "face_detected": 1.0,
            "pupil_proxy_relative": 1.0,
        },
    )


_FACE_MODEL_ENV = "ITRACE_FACE_LANDMARKER_MODEL"
_Detector = Callable[[NDArray[np.uint8], float], FloatArray | None]


def _local_model_path(configured: str) -> Path:
    """Reject network shares and URIs before any filesystem lookup."""
    name = configured.replace("\\", "/")
    # Preserve Windows drive letters, including on hosts that parse POSIX paths.
    if name.startswith("//") or "://" in name or re.match(r"^[A-Za-z][A-Za-z0-9+.-]+:", name):
        raise RuntimeError(f"Set {_FACE_MODEL_ENV} to a local file, without a URI or share prefix.")
    return Path(configured)


def _face_model_path(mp: Any, configured: str | None) -> Path | None:
    """Select legacy Face Mesh only when no Tasks model has been requested."""
    mesh = getattr(getattr(mp, "solutions", None), "face_mesh", None)
    if not configured and callable(getattr(mesh, "FaceMesh", None)):
        return None
    vision = getattr(getattr(mp, "tasks", None), "vision", None)
    if not hasattr(vision, "FaceLandmarker"):
        msg = "MediaPipe Tasks FaceLandmarker is unavailable. Run uv sync --locked --extra capture."
        raise RuntimeError(msg)
    if configured:
        path = _local_model_path(configured)
        try:
            if path.is_file():
                return path.absolute()
        except OSError:
            pass
    msg = f"Set {_FACE_MODEL_ENV} to a local face_landmarker.task file (see README.md)."
    raise RuntimeError(msg)


def _face_coordinates(points: Sequence[Any]) -> FloatArray:
    """Preserve the normalized XYZ order used by the existing iris estimators."""
    if len(points) <= max(EYE_BOX_LANDMARKS):
        raise RuntimeError("MediaPipe face landmarks are missing the required iris points.")
    return np.array([[p.x, p.y, p.z] for p in points], dtype=np.float64)


def _video_timestamp_ms(elapsed_s: float, previous_ms: int) -> int:
    """Round down for Tasks, advancing ties without modifying the capture clock."""
    return max(previous_ms + 1, int(elapsed_s * 1000))


@contextmanager
def _face_detector(mp: Any, model_path: Path | None) -> Iterator[_Detector]:
    """Open one synchronous detector per stream, before any camera access."""
    if model_path is None:
        with mp.solutions.face_mesh.FaceMesh(refine_landmarks=True, max_num_faces=1) as mesh:

            def detect_mesh(rgb: NDArray[np.uint8], _elapsed_s: float) -> FloatArray | None:
                faces = mesh.process(rgb).multi_face_landmarks
                return _face_coordinates(faces[0].landmark) if faces else None

            yield detect_mesh
        return

    try:
        vision = mp.tasks.vision
        options = vision.FaceLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(model_path)),
            running_mode=vision.RunningMode.VIDEO,
            num_faces=1,
        )
        detector = vision.FaceLandmarker.create_from_options(options)
    except (IndexError, OSError, RuntimeError, ValueError):
        # Backend errors can include a local path and reach browser diagnostics.
        msg = f"Cannot load Face Landmarker. Check the model file set by {_FACE_MODEL_ENV}."
        raise RuntimeError(msg) from None

    with detector:
        previous_ms = -1

        def detect_video(rgb: NDArray[np.uint8], elapsed_s: float) -> FloatArray | None:
            nonlocal previous_ms
            previous_ms = _video_timestamp_ms(elapsed_s, previous_ms)
            image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            faces = detector.detect_for_video(image, previous_ms).face_landmarks
            return _face_coordinates(faces[0]) if faces else None

        yield detect_video


@dataclass(slots=True)
class WebcamSource:
    """Live webcam capture + MediaPipe landmark extraction (optional backend).

    Set ``ITRACE_FACE_LANDMARKER_MODEL`` to a local Tasks bundle before
    construction. Without it, capture requires legacy Face Mesh. Construction
    checks the dependencies and model path. Streaming loads the detector
    before opening the camera.
    """

    camera_index: int = 0
    max_angle_deg: float = 25.0
    _cv2: object = field(default=None, repr=False)
    _mp_face: object = field(default=None, repr=False)
    _model_path: Path | None = field(init=False, repr=False)
    timestamp_origin_s: float | None = field(default=None, kw_only=True)
    _stop_requested: Callable[[], bool] = field(
        default=lambda: False, kw_only=True, repr=False, compare=False
    )

    def __post_init__(self) -> None:
        if self.timestamp_origin_s is not None:
            try:
                valid_origin = type(self.timestamp_origin_s) in (int, float) and math.isfinite(
                    self.timestamp_origin_s
                )
            except OverflowError as exc:
                msg = "timestamp_origin_s must be finite"
                raise ValueError(msg) from exc
            if not valid_origin:
                msg = "timestamp_origin_s must be finite"
                raise ValueError(msg)
        self._cv2, self._mp_face = _require_capture_deps()
        self._model_path = _face_model_path(self._mp_face, os.environ.get(_FACE_MODEL_ENV))

    def _open_detector(self, resources: ExitStack) -> _Detector:
        cv2: Any = self._cv2
        detect = resources.enter_context(_face_detector(self._mp_face, self._model_path))
        return lambda frame, elapsed: detect(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB), elapsed)

    def _open_camera(self, resources: ExitStack) -> Callable[[], tuple[bool, Any]]:
        cv2: Any = self._cv2
        cap = cv2.VideoCapture(self.camera_index)
        resources.callback(cap.release)
        if not cap.isOpened() and not self._stop_requested():
            msg = f"could not open camera index {self.camera_index}"
            raise RuntimeError(msg)
        return lambda: cap.read()

    def _iter_webcam_frames(
        self,
        max_frames: int | None = None,
    ) -> Generator[_WebcamFrame, None, None]:
        """Yield camera frames with optional iris landmarks."""
        with ExitStack() as resources:
            if self._stop_requested():
                return
            detect = self._open_detector(resources)
            if self._stop_requested():
                return
            read = self._open_camera(resources)
            read_count = 0
            yielded = 0
            start = time.monotonic()
            while max_frames is None or read_count < max_frames:
                # Opening the device can block too. Once a read starts, the
                # owner must finish handling that frame even if Stop arrives.
                if self._stop_requested():
                    return
                ok, frame = read()
                frame_index = read_count
                read_count += 1
                if not ok:
                    break
                now = time.monotonic()
                elapsed = now - start
                t = now - (start if self.timestamp_origin_s is None else self.timestamp_origin_s)
                fps = read_count / elapsed if elapsed > 0.0 else 0.0
                landmarks = detect(frame, elapsed)
                if landmarks is not None:
                    yielded += 1
                yield _WebcamFrame(
                    frame=frame,
                    frame_index=frame_index,
                    timestamp_s=t,
                    landmarks=landmarks,
                    fps_estimate_hz=yielded / elapsed
                    if landmarks is not None and elapsed > 0.0
                    else fps,
                )

    def frames(self, max_frames: int | None = None) -> Iterator[CaptureSample]:
        """Yield timestamped capture samples from the live camera."""
        with closing(self._iter_webcam_frames(max_frames=max_frames)) as frames:
            for webcam_frame in frames:
                if webcam_frame.landmarks is None:
                    continue
                yield iris_landmarks_to_capture_sample(
                    webcam_frame.landmarks,
                    t=webcam_frame.timestamp_s,
                    frame_index=webcam_frame.frame_index,
                    fps_estimate_hz=webcam_frame.fps_estimate_hz,
                    max_angle_deg=self.max_angle_deg,
                )

    def gaze_frames(
        self, max_frames: int | None = None
    ) -> Iterator[GazeSample]:  # pragma: no cover
        """Compatibility iterator yielding only gaze samples."""
        for sample in self.frames(max_frames=max_frames):
            yield sample.gaze

    def live_frames(
        self,
        max_frames: int | None = None,
        *,
        crop_padding_fraction: float = 0.70,
        jpeg_quality: int = 85,
    ) -> Iterator[LiveFrameSample]:  # pragma: no cover
        """Yield capture samples with live eye crops for the HTML orchestrator."""
        cv2 = self._cv2
        with closing(self._iter_webcam_frames(max_frames=max_frames)) as frames:
            for webcam_frame in frames:
                frame = webcam_frame.frame
                frame_height, frame_width = int(frame.shape[0]), int(frame.shape[1])
                if webcam_frame.landmarks is None:
                    eye_box = _default_eye_box(frame_width, frame_height)
                    capture = CaptureSample(
                        frame_index=webcam_frame.frame_index,
                        timestamp_s=webcam_frame.timestamp_s,
                        gaze=GazeSample(
                            t=webcam_frame.timestamp_s,
                            x=float("nan"),
                            y=float("nan"),
                            y_axis=GazeYAxis.UP,
                        ),
                        pupil=PupilSample(
                            t=webcam_frame.timestamp_s,
                            size=float("nan"),
                            unit=PupilUnit.RELATIVE,
                        ),
                        fps_estimate_hz=webcam_frame.fps_estimate_hz,
                        quality={"face_detected": 0.0},
                    )
                else:
                    capture = iris_landmarks_to_capture_sample(
                        webcam_frame.landmarks,
                        t=webcam_frame.timestamp_s,
                        frame_index=webcam_frame.frame_index,
                        fps_estimate_hz=webcam_frame.fps_estimate_hz,
                        max_angle_deg=self.max_angle_deg,
                    )
                    eye_box = eye_box_from_landmarks(
                        webcam_frame.landmarks,
                        frame_width=frame_width,
                        frame_height=frame_height,
                        padding_fraction=crop_padding_fraction,
                    )
                yield LiveFrameSample(
                    capture=capture,
                    frame_width=frame_width,
                    frame_height=frame_height,
                    eye_box=eye_box,
                    eye_crop_jpeg=encode_eye_crop_jpeg_base64(
                        frame,
                        eye_box,
                        cv2_module=cv2,
                        jpeg_quality=jpeg_quality,
                    ),
                )


def _require_cv2() -> Any:
    """Import cv2 lazily for JPEG encoding helpers."""
    try:
        import cv2
    except ModuleNotFoundError as exc:
        msg = (
            "JPEG eye-crop encoding needs the 'capture' extra. Install it with:\n"
            "    uv sync --extra capture\n"
            f"Missing module: {exc.name}"
        )
        raise RuntimeError(msg) from exc
    return cv2


def _require_capture_deps() -> tuple[Any, Any]:
    """Import cv2 + mediapipe lazily, raising an actionable error if absent."""
    try:
        import cv2
        import mediapipe as mp
    except ModuleNotFoundError as exc:
        msg = (
            "Webcam capture needs the 'capture' extra. Install it with:\n"
            "    uv sync --extra capture\n"
            "(provides opencv-python and mediapipe). "
            f"Missing module: {exc.name}"
        )
        raise RuntimeError(msg) from exc
    return cv2, mp
