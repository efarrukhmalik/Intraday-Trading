from __future__ import annotations

import numpy as np
import pandas as pd

from intraday_trend_navigator.analysis.models import EvidenceItem, LifecycleAssessment, SessionTrendLedger, TrendEpisode
from intraday_trend_navigator.analysis.models import LIFECYCLE_STATES


def assess_lifecycle(frame: pd.DataFrame, channel: dict[str, object], exhaustion_score: float = 0.0) -> LifecycleAssessment:
    if len(frame) < 30:
        return LifecycleAssessment("new_balance", "uncertain", 0.2, 0, 0, [EvidenceItem("data", "thin", 0, "Not enough bars for lifecycle assessment.")])
    closes = frame["close"].astype(float)
    ranges = (frame["high"] - frame["low"]).astype(float)
    atr = ranges.rolling(14).mean().fillna(ranges.mean()).iloc[-1]
    recent_range = float((frame["high"].tail(24).max() - frame["low"].tail(24).min()) / max(closes.iloc[-1], 1e-9))
    direction = str(channel.get("direction", "flat"))
    quality = str(channel.get("quality", "weak"))
    slope = float(channel.get("slope", 0.0) or 0.0)
    upper = channel.get("upper") or []
    lower = channel.get("lower") or []
    mid = channel.get("mid") or []
    position = 0.5
    if upper and lower:
        width = max(float(upper[-1]) - float(lower[-1]), 1e-9)
        position = (float(closes.iloc[-1]) - float(lower[-1])) / width
    age = _trend_age(closes, direction)
    evidence = [EvidenceItem("channel", f"{direction}/{quality}", 0.4, "Direction and quality from the parallel channel engine."), EvidenceItem("position", f"{position:.2f}", 0.2, "Current close location inside channel."), EvidenceItem("exhaustion", f"{exhaustion_score:.1f}", 0.3, "Composite exhaustion pressure.")]
    if recent_range < 0.018 and abs(slope) < closes.iloc[-1] * 0.00025:
        state, confidence = "compression", 0.72
    elif quality == "valid" and direction in {"up", "down"} and age < 12:
        state, confidence = "initial_expansion", 0.68
    elif exhaustion_score >= 72:
        state, confidence = "transition", 0.66
    elif exhaustion_score >= 58:
        state, confidence = "exhaustion_developing", 0.72
    elif position > 0.86 or position < 0.14:
        state, confidence = "extended_trend", 0.69
    elif quality == "valid" and direction in {"up", "down"}:
        state, confidence = "established_trend", 0.76
    else:
        state, confidence = "new_balance", 0.55
    trend_number = min(4, max(1, 1 + int(max(0, len(_direction_changes(closes))) / 2))) if direction in {"up", "down"} else 0
    if state not in LIFECYCLE_STATES:
        state = "new_balance"
    return LifecycleAssessment(state, direction if direction in {"up", "down"} else "balanced", round(confidence, 3), trend_number, int(age), evidence)


def build_session_ledger(frame: pd.DataFrame, channel: dict[str, object]) -> SessionTrendLedger:
    closes = frame["close"].astype(float)
    changes = _direction_changes(closes)
    episodes: list[TrendEpisode] = []
    if not changes:
        if len(frame):
            ts = frame.index[0].isoformat() if hasattr(frame.index[0], "isoformat") else str(frame.index[0])
            episodes.append(TrendEpisode(1, str(channel.get("direction", "flat")), ts, channel_identifier=str(channel.get("identifier", ""))))
    else:
        for idx, (bar_index, direction) in enumerate(changes[:4], 1):
            ts = frame.index[bar_index].isoformat() if hasattr(frame.index[bar_index], "isoformat") else str(frame.index[bar_index])
            episodes.append(TrendEpisode(idx, direction, ts, confirmation_timestamp=ts, channel_identifier=str(channel.get("identifier", ""))))
    session_date = frame.index[-1].date().isoformat() if len(frame) and hasattr(frame.index[-1], "date") else "sample"
    return SessionTrendLedger(str(frame.attrs.get("symbol", "")), session_date, episodes)


def _trend_age(closes: pd.Series, direction: str) -> int:
    ma = closes.rolling(8).mean().dropna()
    if len(ma) < 3 or direction not in {"up", "down"}:
        return 0
    signs = np.sign(ma.diff().fillna(0).to_numpy())
    expected = 1 if direction == "up" else -1
    age = 0
    for sign in signs[::-1]:
        if sign == expected or sign == 0:
            age += 1
        else:
            break
    return age


def _direction_changes(closes: pd.Series) -> list[tuple[int, str]]:
    ma = closes.rolling(10).mean().dropna()
    if len(ma) < 12:
        return []
    slope = ma.diff().fillna(0)
    signs = np.sign(slope)
    changes: list[tuple[int, str]] = []
    last = 0
    for i, sign in enumerate(signs):
        if sign == 0:
            continue
        if last and sign != last:
            changes.append((int(i + len(closes) - len(ma)), "up" if sign > 0 else "down"))
        last = int(sign)
    return changes