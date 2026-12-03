"""Core data model for iTrace.

All public signal containers live here. The conventions are fixed and enforced
so that no ambiguous quantity ever leaks between layers:

Coordinate & unit conventions
------------------------------
* **Pixels**: screen coordinates, origin top-left, ``x`` increasing rightward,
  ``y`` increasing *downward* (the standard image/screen convention).
* **Degrees of visual angle (dva)**: produced by :mod:`itrace.geometry`. Gaze
  *direction* angles use the mathematical convention where ``0deg`` points right
  and ``+90deg`` points *up*. Gaze positions declare which way the vertical
  coordinate increases. Screen coordinates default to downward-positive.
* **Time**: seconds (float). Either a monotonic clock or Unix epoch; only
  differences are used.
* **Pupil size**: always carries an explicit :class:`PupilUnit` — never a bare
  number whose unit a caller has to guess.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import TypeAlias

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]
IntArray = NDArray[np.int_]
NumericReportDict: TypeAlias = dict[str, float]
ReportPayload: TypeAlias = dict[str, object]


def validate_timestamps(t: FloatArray) -> None:
    """Require a finite, one-dimensional, strictly increasing analysis clock."""
    if t.ndim != 1 or not np.all(np.isfinite(t)) or np.any(np.diff(t) <= 0.0):
        msg = "timestamps must be finite, 1-D, and strictly increasing"
        raise ValueError(msg)


def _snapshot(values: FloatArray) -> FloatArray:
    result = np.array(values, dtype=np.float64, copy=True)
    result.flags.writeable = False
    return result


class EventType(StrEnum):
    """Oculomotor event categories (REMoDNaV-compatible)."""

    FIXATION = "fixation"
    SACCADE = "saccade"
    PSO = "pso"  # post-saccadic oscillation
    SMOOTH_PURSUIT = "smooth_pursuit"
    BLINK = "blink"


class PupilUnit(StrEnum):
    """Unit attached to every pupil measurement."""

    MM = "mm"
    RELATIVE = "relative"  # pupil-radius / iris-radius ratio (head-distance free)
    PIXELS = "pixels"


class GazeYAxis(StrEnum):
    """Direction of increasing vertical gaze coordinates."""

    DOWN = "down"
    UP = "up"


@dataclass(frozen=True, slots=True)
class GazeSample:
    """A single timestamped gaze position in degrees of visual angle."""

    t: float
    x: float
    y: float
    y_axis: GazeYAxis = field(default=GazeYAxis.DOWN, kw_only=True)

    def __post_init__(self) -> None:
        object.__setattr__(self, "y_axis", GazeYAxis(self.y_axis))


@dataclass(frozen=True, slots=True)
class PupilSample:
    """A single timestamped pupil-size measurement with explicit unit."""

    t: float
    size: float
    unit: PupilUnit = PupilUnit.RELATIVE


@dataclass(frozen=True, slots=True)
class EyeGazeDiagnostic:
    """One eye's landmark-derived gaze diagnostic in degrees and normalized units."""

    eye: str
    yaw_deg: float
    pitch_deg: float
    iris_offset_x: float
    iris_offset_y: float
    pupil_proxy_relative: float


@dataclass(frozen=True, slots=True)
class BinocularGazeSample:
    """Binocular gaze estimate plus per-eye diagnostics from one landmark frame."""

    t: float
    gaze: GazeSample
    right: EyeGazeDiagnostic
    left: EyeGazeDiagnostic
    vergence_x_deg: float
    vertical_disparity_deg: float
    asymmetry_deg: float
    pupil_proxy_relative: float


@dataclass(frozen=True, slots=True)
class Saccade:
    """A detected saccade with its main dynamics."""

    onset_idx: int
    offset_idx: int
    onset_t: float
    offset_t: float
    amplitude_deg: float
    direction_deg: float
    peak_velocity_deg_s: float

    @property
    def duration_s(self) -> float:
        return self.offset_t - self.onset_t


@dataclass(frozen=True, slots=True)
class Microsaccade:
    """A detected (binocular-agnostic) microsaccade, Engbert & Kliegl style."""

    onset_idx: int
    offset_idx: int
    amplitude_deg: float
    peak_velocity_deg_s: float
    direction_deg: float


@dataclass(frozen=True, slots=True)
class SmoothPursuit:
    """A provisional smooth-pursuit interval from sustained moderate velocity."""

    onset_idx: int
    offset_idx: int
    onset_t: float
    offset_t: float
    mean_velocity_deg_s: float
    direction_deg: float

    @property
    def duration_s(self) -> float:
        return self.offset_t - self.onset_t


@dataclass(frozen=True, slots=True)
class PSO:
    """A candidate post-saccadic oscillation after a detected saccade."""

    onset_idx: int
    offset_idx: int
    onset_t: float
    offset_t: float
    peak_velocity_deg_s: float
    parent_saccade_idx: int

    @property
    def duration_s(self) -> float:
        return self.offset_t - self.onset_t


@dataclass(frozen=True, slots=True)
class AOI:
    """An Area of Interest (bounding box in screen or visual angle space)."""

    name: str
    x: float
    y: float
    w: float
    h: float

    def __post_init__(self) -> None:
        if not self.name.strip():
            msg = "AOI name must be a non-empty string"
            raise ValueError(msg)
        if self.w <= 0.0 or self.h <= 0.0:
            msg = "AOI width and height must be positive"
            raise ValueError(msg)

    def contains(self, px: float, py: float) -> bool:
        """Check if point (px, py) lies within this bounding box."""
        return self.x <= px <= (self.x + self.w) and self.y <= py <= (self.y + self.h)

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "x": self.x,
            "y": self.y,
            "w": self.w,
            "h": self.h,
        }


@dataclass(frozen=True, slots=True)
class Fixation:
    """A detected fixation (period of stable gaze)."""

    onset_idx: int
    offset_idx: int
    onset_t: float
    offset_t: float
    centroid_x: float
    centroid_y: float

    @property
    def duration_s(self) -> float:
        return self.offset_t - self.onset_t


@dataclass(frozen=True, slots=True)
class GazeStream:
    """Aligned x/y/t gaze arrays in degrees of visual angle.

    Equal length is validated on construction. The arrays are stored as
    ``float64`` copies so a stream is an immutable snapshot. ``y_axis`` states
    which way ``y`` increases and defaults to the screen convention.
    """

    t: FloatArray
    x: FloatArray
    y: FloatArray
    y_axis: GazeYAxis = field(default=GazeYAxis.DOWN, kw_only=True)

    def __post_init__(self) -> None:
        t = _snapshot(self.t)
        x = _snapshot(self.x)
        y = _snapshot(self.y)
        if not (t.shape == x.shape == y.shape):
            msg = (
                f"GazeStream requires equal-length t/x/y; got t={t.shape}, x={x.shape}, y={y.shape}"
            )
            raise ValueError(msg)
        if t.ndim != 1:
            msg = f"GazeStream arrays must be 1-D; got ndim={t.ndim}"
            raise ValueError(msg)
        # Bypass frozen to store normalized copies.
        object.__setattr__(self, "t", t)
        object.__setattr__(self, "x", x)
        object.__setattr__(self, "y", y)
        object.__setattr__(self, "y_axis", GazeYAxis(self.y_axis))

    def __len__(self) -> int:
        return int(self.t.shape[0])

    @property
    def sampling_rate_hz(self) -> float:
        """Median sampling rate inferred from timestamps."""
        validate_timestamps(self.t)
        if len(self) < 2:
            msg = "Need >=2 samples to infer sampling rate"
            raise ValueError(msg)
        dt = float(np.median(np.diff(self.t)))
        if dt <= 0:
            msg = "Non-increasing timestamps; cannot infer sampling rate"
            raise ValueError(msg)
        return 1.0 / dt


@dataclass(frozen=True, slots=True)
class PupilStream:
    """Aligned pupil-size / time arrays with a single unit."""

    t: FloatArray
    size: FloatArray
    unit: PupilUnit = PupilUnit.RELATIVE

    def __post_init__(self) -> None:
        t = _snapshot(self.t)
        size = _snapshot(self.size)
        if t.shape != size.shape:
            msg = f"PupilStream requires equal-length t/size; got {t.shape} vs {size.shape}"
            raise ValueError(msg)
        if t.ndim != 1:
            msg = f"PupilStream arrays must be 1-D; got ndim={t.ndim}"
            raise ValueError(msg)
        if not isinstance(self.unit, PupilUnit):
            msg = "PupilStream unit must be a PupilUnit"
            raise ValueError(msg)
        object.__setattr__(self, "t", t)
        object.__setattr__(self, "size", size)

    def __len__(self) -> int:
        return int(self.t.shape[0])


@dataclass(frozen=True, slots=True)
class SessionReport:
    """Structured result of analysing one recording."""

    n_samples: int
    duration_s: float
    fixations: list[Fixation]
    saccades: list[Saccade]
    microsaccades: list[Microsaccade] = field(default_factory=list)
    smooth_pursuits: list[SmoothPursuit] = field(default_factory=list)
    psos: list[PSO] = field(default_factory=list)
    scanpath: str = ""
    main_sequence: NumericReportDict = field(default_factory=dict)
    pupil: NumericReportDict = field(default_factory=dict)
    quality: NumericReportDict = field(default_factory=dict)
    config: ReportPayload = field(default_factory=dict)

    def to_dict(self) -> ReportPayload:
        """JSON-serialisable summary (events collapsed to plain records)."""
        return {
            "n_samples": self.n_samples,
            "duration_s": self.duration_s,
            "n_fixations": len(self.fixations),
            "n_saccades": len(self.saccades),
            "n_microsaccades": len(self.microsaccades),
            "n_smooth_pursuits": len(self.smooth_pursuits),
            "n_psos": len(self.psos),
            "scanpath": self.scanpath,
            "main_sequence": self.main_sequence,
            "pupil": self.pupil,
            "quality": self.quality,
            "config": self.config,
            "saccades": [
                {
                    "onset_t": s.onset_t,
                    "offset_t": s.offset_t,
                    "amplitude_deg": s.amplitude_deg,
                    "direction_deg": s.direction_deg,
                    "peak_velocity_deg_s": s.peak_velocity_deg_s,
                    "duration_s": s.duration_s,
                }
                for s in self.saccades
            ],
            "psos": [
                {
                    "onset_t": p.onset_t,
                    "offset_t": p.offset_t,
                    "duration_s": p.duration_s,
                    "peak_velocity_deg_s": p.peak_velocity_deg_s,
                    "parent_saccade_idx": p.parent_saccade_idx,
                }
                for p in self.psos
            ],
            "smooth_pursuits": [
                {
                    "onset_t": p.onset_t,
                    "offset_t": p.offset_t,
                    "duration_s": p.duration_s,
                    "mean_velocity_deg_s": p.mean_velocity_deg_s,
                    "direction_deg": p.direction_deg,
                }
                for p in self.smooth_pursuits
            ],
            "fixations": [
                {
                    "onset_t": f.onset_t,
                    "offset_t": f.offset_t,
                    "duration_s": f.duration_s,
                    "centroid_x": f.centroid_x,
                    "centroid_y": f.centroid_y,
                }
                for f in self.fixations
            ],
        }
