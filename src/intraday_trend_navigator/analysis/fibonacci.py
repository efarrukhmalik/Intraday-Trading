from __future__ import annotations

import pandas as pd

from intraday_trend_navigator.analysis.models import FibAnchor, FibLevel, FibonacciAnalysis, HorizontalLevel, Pivot

RETRACEMENTS = [0.0, 0.23, 0.38, 0.5, 0.62, 0.76, 1.0]
EXTENSIONS = [1.23, 1.38]


def build_fibonacci_analysis(frame: pd.DataFrame, pivots: list[Pivot] | None = None, levels: list[HorizontalLevel] | None = None) -> FibonacciAnalysis:
    """Build Fibonacci levels from the chart's actual high/low range.

    Pivots are still accepted for API compatibility, but the chapter charts use the
    visible high and low as anchors so retracements/extensions match what a trader
    sees on the page.
    """

    levels = levels or []
    warnings: list[str] = []
    if frame.empty or not {"high", "low"}.issubset(frame.columns):
        return FibonacciAnalysis("uncertain", [], [], [], ["No chart high/low range available for Fibonacci anchors."])

    high_series = frame["high"].dropna()
    low_series = frame["low"].dropna()
    if high_series.empty or low_series.empty:
        return FibonacciAnalysis("uncertain", [], [], [], ["Chart high/low range contains no valid values."])

    high_timestamp = high_series.idxmax()
    low_timestamp = low_series.idxmin()
    high_price = float(high_series.loc[high_timestamp])
    low_price = float(low_series.loc[low_timestamp])
    impulse = high_price - low_price
    if impulse <= 0:
        return FibonacciAnalysis("uncertain", [], [], [], ["Zero-width chart range rejected for Fibonacci anchors."])

    high_index = frame.index.get_loc(high_timestamp)
    low_index = frame.index.get_loc(low_timestamp)
    if isinstance(high_index, slice) or isinstance(low_index, slice):
        warnings.append("Duplicate high/low anchor timestamp detected; first matching timestamp used.")
        high_index = high_index.start if isinstance(high_index, slice) else high_index
        low_index = low_index.start if isinstance(low_index, slice) else low_index
    direction = "up" if int(high_index) > int(low_index) else "down"
    anchors = [
        FibAnchor("Low", low_timestamp.isoformat() if hasattr(low_timestamp, "isoformat") else str(low_timestamp), round(low_price, 6), "Lowest chart low used as Fibonacci range anchor."),
        FibAnchor("High", high_timestamp.isoformat() if hasattr(high_timestamp, "isoformat") else str(high_timestamp), round(high_price, 6), "Highest chart high used as Fibonacci range anchor."),
    ]

    retracements: list[FibLevel] = []
    extensions: list[FibLevel] = []
    for ratio in RETRACEMENTS:
        price = high_price - impulse * ratio if direction == "up" else low_price + impulse * ratio
        retracements.append(_level("retracement", ratio, price, levels))
    for ratio in EXTENSIONS:
        price = high_price + impulse * (ratio - 1.0) if direction == "up" else low_price - impulse * (ratio - 1.0)
        extensions.append(_level("extension", ratio, price, levels))
    return FibonacciAnalysis(direction, anchors, retracements, extensions, warnings)


def build_fib_trade_plan(frame: pd.DataFrame, fibs: FibonacciAnalysis, trend_direction: str) -> dict[str, object]:
    """Choose one fib-based entry, stop, and target for the execution chart."""

    if frame.empty or not fibs.anchors:
        return {}
    direction = trend_direction if trend_direction in {"up", "down"} else fibs.direction
    if direction not in {"up", "down"}:
        return {}
    close = float(frame["close"].iloc[-1])
    anchor_prices = {anchor.label.lower(): float(anchor.price) for anchor in fibs.anchors}
    low_anchor = anchor_prices.get("low")
    high_anchor = anchor_prices.get("high")
    if low_anchor is None or high_anchor is None:
        return {}
    retracements = sorted(fibs.retracements, key=lambda level: level.ratio)
    extensions = sorted(fibs.extensions, key=lambda level: level.ratio)
    if direction == "up":
        entry_level = _nearest_level(retracements, close, prefer="below") or _nearest_level(retracements, close, prefer="any")
        target_level = _first_level(extensions, close, prefer="above") or (extensions[-1] if extensions else None)
        stop = low_anchor
        side = "Long"
    else:
        entry_level = _nearest_level(retracements, close, prefer="above") or _nearest_level(retracements, close, prefer="any")
        target_level = _first_level(extensions, close, prefer="below") or (extensions[-1] if extensions else None)
        stop = high_anchor
        side = "Short"
    if entry_level is None or target_level is None:
        return {}
    return {
        "direction": direction,
        "side": side,
        "entry": round(float(entry_level.price), 6),
        "stop": round(float(stop), 6),
        "target": round(float(target_level.price), 6),
        "entry_label": f"Entry {entry_level.label}",
        "stop_label": "Stop Anchor",
        "target_label": f"Target {target_level.label}",
        "basis": f"{side}: entry at {entry_level.label} retracement, stop beyond chart anchor, target at {target_level.label} extension.",
    }


def _nearest_level(levels: list[FibLevel], close: float, prefer: str) -> FibLevel | None:
    candidates = levels
    if prefer == "below":
        candidates = [level for level in levels if float(level.price) <= close]
    elif prefer == "above":
        candidates = [level for level in levels if float(level.price) >= close]
    if not candidates:
        return None
    return min(candidates, key=lambda level: abs(float(level.price) - close))


def _first_level(levels: list[FibLevel], close: float, prefer: str) -> FibLevel | None:
    if prefer == "above":
        candidates = [level for level in levels if float(level.price) > close]
        return min(candidates, key=lambda level: float(level.price), default=None)
    if prefer == "below":
        candidates = [level for level in levels if float(level.price) < close]
        return max(candidates, key=lambda level: float(level.price), default=None)
    return None


def _level(level_type: str, ratio: float, price: float, levels: list[HorizontalLevel]) -> FibLevel:
    evidence: list[str] = []
    for level in levels:
        tolerance = max(abs(price) * 0.0015, 1e-9)
        if abs(level.price - price) <= tolerance:
            evidence.append(f"near {level.kind} {level.price}")
    return FibLevel(level_type, ratio, round(float(price), 6), f"{ratio * 100:.0f}%", bool(evidence), evidence)

