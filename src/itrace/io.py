"""Read/write gaze and pupil time-series as tabular CSV (pandas-backed)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .types import GazeStream, GazeYAxis, PupilStream, PupilUnit


def write_gaze_csv(stream: GazeStream, path: str | Path) -> Path:
    """Write ``t,x,y`` and add a ``y_axis`` column for upward-positive gaze."""
    df = pd.DataFrame({"t": stream.t, "x": stream.x, "y": stream.y})
    if stream.y_axis is GazeYAxis.UP:
        df["y_axis"] = stream.y_axis.value
    out = Path(path)
    df.to_csv(out, index=False)
    return out


def read_gaze_csv(path: str | Path) -> GazeStream:
    """Read ``t,x,y`` with an optional, consistent ``y_axis`` column."""
    df = pd.read_csv(path)
    missing = {"t", "x", "y"} - set(df.columns)
    if missing:
        msg = f"gaze CSV missing columns: {sorted(missing)}"
        raise ValueError(msg)
    y_axis = GazeYAxis.DOWN
    if "y_axis" in df.columns and len(df):
        axes = df["y_axis"]
        if axes.isna().any() or axes.nunique() != 1:
            msg = "gaze CSV y_axis column must contain one consistent, non-missing axis"
            raise ValueError(msg)
        y_axis = GazeYAxis(axes.iloc[0])
    return GazeStream(
        t=df["t"].to_numpy(dtype=np.float64),
        x=df["x"].to_numpy(dtype=np.float64),
        y=df["y"].to_numpy(dtype=np.float64),
        y_axis=y_axis,
    )


def write_pupil_csv(stream: PupilStream, path: str | Path) -> Path:
    """Write a pupil stream to ``t,size,unit`` CSV. Returns the written path."""
    df = pd.DataFrame(
        {"t": stream.t, "size": stream.size, "unit": [stream.unit.value] * len(stream)}
    )
    out = Path(path)
    df.to_csv(out, index=False)
    return out


def read_pupil_csv(path: str | Path) -> PupilStream:
    """Read a ``t,size[,unit]`` CSV back into a PupilStream."""
    df = pd.read_csv(path)
    missing = {"t", "size"} - set(df.columns)
    if missing:
        msg = f"pupil CSV missing columns: {sorted(missing)}"
        raise ValueError(msg)
    unit = PupilUnit.RELATIVE
    if "unit" in df.columns and len(df):
        units = df["unit"]
        if units.isna().any() or units.nunique() != 1:
            msg = "pupil CSV unit column must contain one consistent, non-missing unit"
            raise ValueError(msg)
        unit = PupilUnit(units.iloc[0])
    return PupilStream(
        t=df["t"].to_numpy(dtype=np.float64),
        size=df["size"].to_numpy(dtype=np.float64),
        unit=unit,
    )
