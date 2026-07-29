from __future__ import annotations

import numpy as np
import pandas as pd

from intraday_trend_navigator.analysis.models import EvidenceItem, ExhaustionAssessment, FibonacciAnalysis


def assess_exhaustion(frame: pd.DataFrame, channel: dict[str, object], fibs: FibonacciAnalysis | None = None) -> ExhaustionAssessment:
    if len(frame) < 30:
        return ExhaustionAssessment(0.0, "wait", {}, [EvidenceItem("data", "thin", 0, "Not enough bars for exhaustion scoring.")])
    closes = frame["close"].astype(float)
    highs = frame["high"].astype(float)
    lows = frame["low"].astype(float)
    ranges = (highs - lows).replace(0, np.nan).ffill().fillna(0)
    direction = str(channel.get("direction", "flat"))
    progress = _progress_decay(closes, direction)
    overlap = float((ranges.tail(12).mean() / max(ranges.tail(36).mean(), 1e-9)))
    close_location = ((closes.tail(8) - lows.tail(8)) / ranges.tail(8).replace(0, np.nan)).fillna(0.5)
    weak_close = float(1 - close_location.mean()) if direction == "up" else float(close_location.mean()) if direction == "down" else 0.3
    distance_component = _outer_channel_pressure(closes.iloc[-1], channel)
    fib_component = _fib_extension_pressure(closes.iloc[-1], fibs)
    volume_component = 0.0
    if "volume" in frame and frame["volume"].tail(30).mean() > 0:
        vol = frame["volume"].astype(float)
        volume_component = float(min(1.0, vol.tail(3).mean() / max(vol.tail(30).median(), 1e-9) / 2.5))
    components = {
        "price_progress": round(progress * 25, 2),
        "overlap": round(min(overlap, 1.5) / 1.5 * 15, 2),
        "weak_close_location": round(min(max(weak_close, 0), 1) * 15, 2),
        "outer_channel_pressure": round(distance_component * 20, 2),
        "fibonacci_extension": round(fib_component * 15, 2),
        "volume_climax": round(volume_component * 10, 2),
    }
    score = min(100.0, sum(components.values()))
    if score >= 75:
        action = "exit"
    elif score >= 58:
        action = "reduce"
    elif score >= 42:
        action = "hold"
    else:
        action = "enter"
    evidence = [EvidenceItem(k, str(v), v / 100, "Exhaustion component score.") for k, v in components.items()]
    return ExhaustionAssessment(round(score, 2), action, components, evidence)


def _progress_decay(closes: pd.Series, direction: str) -> float:
    chunks = np.array_split(closes.tail(36).to_numpy(dtype=float), 3)
    moves = [chunk[-1] - chunk[0] for chunk in chunks if len(chunk) > 1]
    if len(moves) < 3:
        return 0.0
    if direction == "up":
        return float(max(0, moves[0] - moves[-1]) / max(abs(moves[0]), 1e-9))
    if direction == "down":
        return float(max(0, abs(moves[0]) - abs(moves[-1])) / max(abs(moves[0]), 1e-9))
    return 0.2


def _outer_channel_pressure(close: float, channel: dict[str, object]) -> float:
    upper = channel.get("upper") or []
    lower = channel.get("lower") or []
    if not upper or not lower:
        return 0.0
    width = max(float(upper[-1]) - float(lower[-1]), 1e-9)
    pos = (close - float(lower[-1])) / width
    return float(max(pos - 0.75, 0) / 0.25) if str(channel.get("direction")) == "up" else float(max(0.25 - pos, 0) / 0.25)


def _fib_extension_pressure(close: float, fibs: FibonacciAnalysis | None) -> float:
    if not fibs or not fibs.extensions:
        return 0.0
    ext_prices = [level.price for level in fibs.extensions if level.ratio >= 1.272]
    if not ext_prices:
        return 0.0
    if fibs.direction == "up":
        reached = [p for p in ext_prices if close >= p]
    else:
        reached = [p for p in ext_prices if close <= p]
    return min(1.0, len(reached) / 3)
