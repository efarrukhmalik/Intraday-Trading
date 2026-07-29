from __future__ import annotations

import pandas as pd


def replay_slice(frame: pd.DataFrame, end_index: int) -> pd.DataFrame:
    """Return bars available at a replay step without leaking future rows."""

    if end_index < 0:
        raise ValueError("end_index must be non-negative")
    if frame.empty:
        return frame.copy()
    safe_end = min(int(end_index), len(frame) - 1)
    sliced = frame.iloc[: safe_end + 1].copy()
    sliced.attrs.update(frame.attrs)
    sliced.attrs["replay_end_index"] = safe_end
    return sliced


def replay_windows(frame: pd.DataFrame, minimum_bars: int = 60, step: int = 1):
    if minimum_bars < 1 or step < 1:
        raise ValueError("minimum_bars and step must be positive")
    for end_index in range(minimum_bars - 1, len(frame), step):
        yield end_index, replay_slice(frame, end_index)
