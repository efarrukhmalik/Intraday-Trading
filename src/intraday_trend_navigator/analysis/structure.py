from __future__ import annotations

from dataclasses import asdict
import numpy as np
import pandas as pd

from intraday_trend_navigator.analysis.models import EvidenceItem, HorizontalLevel, Pivot, TrendChannel


def validate_data(symbol: str, profile: str, frame: pd.DataFrame):
    from intraday_trend_navigator.analysis.models import DataQualityReport
    notes: list[str] = []
    row_count = len(frame)
    status = "pass"
    if row_count < 30:
        status = "blocked"
        notes.append("Not enough rows for a reliable profile.")
    elif row_count < 60:
        status = "warning"
        notes.append("Row count is usable but thin.")
    duplicate_rows = int(frame.index.duplicated().sum()) if not frame.empty else 0
    if duplicate_rows:
        status = "warning"
        notes.append(f"{duplicate_rows} duplicate timestamps detected.")
    if {"open", "high", "low", "close"}.issubset(frame.columns):
        invalid = int(((frame["high"] < frame[["open", "close"]].max(axis=1)) | (frame["low"] > frame[["open", "close"]].min(axis=1))).sum())
        if invalid:
            status = "warning"
            notes.append(f"{invalid} invalid OHLC relationships detected.")
    last_close = None if frame.empty else float(frame["close"].dropna().iloc[-1])
    last_timestamp = "" if frame.empty else frame.index[-1].isoformat()
    return DataQualityReport(symbol, profile, str(frame.attrs.get("source", "unknown")), row_count, last_timestamp, round(last_close, 4) if last_close is not None else None, status, notes or ["Data profile completed."])


def detect_pivots(frame: pd.DataFrame, left: int = 15, right: int = 15, volatility_scale: bool = True) -> list[Pivot]:
    if len(frame) < left + right + 3:
        return []
    highs = frame["high"].to_numpy(dtype=float)
    lows = frame["low"].to_numpy(dtype=float)
    atr = (frame["high"] - frame["low"]).rolling(14).median().fillna(frame["high"] - frame["low"]).to_numpy(dtype=float)
    pivots: list[Pivot] = []
    for idx in range(left, len(frame) - right):
        high_window = highs[idx - left : idx + right + 1]
        low_window = lows[idx - left : idx + right + 1]
        scale = max(float(atr[idx]), 1e-9) if volatility_scale else 1.0
        timestamp = frame.index[idx].isoformat() if hasattr(frame.index[idx], "isoformat") else str(frame.index[idx])
        if highs[idx] >= high_window.max() and highs[idx] > np.delete(high_window, left).max():
            strength = float((highs[idx] - np.median(high_window)) / scale)
            pivots.append(Pivot(timestamp, idx, round(float(highs[idx]), 6), "high", idx + right, round(strength, 4)))
        if lows[idx] <= low_window.min() and lows[idx] < np.delete(low_window, left).min():
            strength = float((np.median(low_window) - lows[idx]) / scale)
            pivots.append(Pivot(timestamp, idx, round(float(lows[idx]), 6), "low", idx + right, round(strength, 4)))
    return pivots


def _robust_line(points: list[Pivot]) -> tuple[float, float, float]:
    if len(points) < 2:
        return 0.0, 0.0, 0.0
    xs = np.array([p.index for p in points], dtype=float)
    ys = np.array([p.price for p in points], dtype=float)
    slopes = []
    for i in range(len(points)):
        for j in range(i + 1, len(points)):
            dx = xs[j] - xs[i]
            if abs(dx) > 1e-9:
                slopes.append((ys[j] - ys[i]) / dx)
    slope = float(np.median(slopes)) if slopes else float(np.polyfit(xs, ys, 1)[0])
    intercept = float(np.median(ys - slope * xs))
    residual = ys - (slope * xs + intercept)
    mad = float(np.median(np.abs(residual))) if len(residual) else 0.0
    return slope, intercept, mad


def _line_from_two_pivots(points: list[Pivot]) -> tuple[float, float]:
    first, second = points[-2], points[-1]
    dx = float(second.index - first.index)
    if abs(dx) <= 1e-9:
        return 0.0, float(first.price)
    slope = float((second.price - first.price) / dx)
    intercept = float(first.price - slope * first.index)
    return slope, intercept


def build_parallel_channel(frame: pd.DataFrame, pivots: list[Pivot] | None = None, window: int = 96) -> TrendChannel:
    if len(frame) < 20:
        return TrendChannel("channel_unavailable", "flat", 0.0, 0.0, 0.0, 0.0, "invalid", rejection_reason="Not enough bars for channel construction.")
    sub = frame.tail(window).copy()
    offset = len(frame) - len(sub)
    primary_pivots = list(pivots) if pivots is not None else detect_pivots(frame)
    close = sub["close"].to_numpy(dtype=float)
    high_values = sub["high"].to_numpy(dtype=float)
    low_values = sub["low"].to_numpy(dtype=float)
    bar_range = np.maximum(high_values - low_values, 1e-9)
    x_local = np.arange(len(sub), dtype=float)
    global_x = x_local + offset
    poly_slope = float(np.polyfit(global_x, close, 1)[0])
    last_close = float(close[-1])

    def _candidate(direction: str, anchor_points: list[Pivot], pivot_size: int) -> TrendChannel | None:
        slope, intercept = _line_from_two_pivots(anchor_points)
        if direction == "up" and slope <= 0:
            return None
        if direction == "down" and slope >= 0:
            return None
        anchor_line = slope * global_x + intercept
        min_width = float(np.median(bar_range)) * 3.0
        if direction == "up":
            positive_distances = high_values - anchor_line
            positive_distances = positive_distances[positive_distances > 0]
            width = max(float(np.max(positive_distances)) if len(positive_distances) else 0.0, min_width)
            lower = anchor_line
            upper = anchor_line + width
        else:
            positive_distances = anchor_line - low_values
            positive_distances = positive_distances[positive_distances > 0]
            width = max(float(np.max(positive_distances)) if len(positive_distances) else 0.0, min_width)
            upper = anchor_line
            lower = anchor_line - width
        if width <= 0:
            return None
        if not (float(lower[-1]) <= last_close <= float(upper[-1])):
            return None
        mid = (upper + lower) / 2
        inside = ((close <= upper) & (close >= lower))
        violation_rate = 1.0 - float(inside.mean())
        anchor_prices = np.array([point.price for point in anchor_points], dtype=float)
        anchor_x = np.array([point.index for point in anchor_points], dtype=float)
        residual = anchor_prices - (slope * anchor_x + intercept)
        fit_quality = max(0.0, 1.0 - min(1.0, float(np.max(np.abs(residual))) / max(width, 1e-9)))
        direction_alignment = 1.0 if (direction == "up" and poly_slope >= 0) or (direction == "down" and poly_slope <= 0) else 0.65
        recency = anchor_points[-1].index / max(len(frame) - 1, 1)
        score = 100 * (0.32 + 0.28 * (1 - min(violation_rate, 1)) + 0.15 * fit_quality + 0.15 * min(abs(slope) / max(float(np.mean(close)) * 0.001, 1e-9), 1) + 0.10 * direction_alignment)
        score += min(5.0, recency * 5.0)
        quality = "valid" if violation_rate <= 0.45 else "weak"
        color = "#159947" if direction == "up" else "#d9362b"
        evidence = [
            EvidenceItem("pivot_size", str(pivot_size), pivot_size, f"Pivot size {pivot_size} used for the accepted two-pivot channel."),
            EvidenceItem("trendline_pivots", "2", 2, f"Trendline anchored on two confirmed pivot {anchor_points[-1].kind}s."),
            EvidenceItem("first_pivot", f"{anchor_points[0].index}:{anchor_points[0].price:.4f}", anchor_points[0].price, "First confirmed pivot used for the trendline."),
            EvidenceItem("second_pivot", f"{anchor_points[1].index}:{anchor_points[1].price:.4f}", anchor_points[1].price, "Second confirmed pivot used for the trendline."),
            EvidenceItem("last_price_inside", "true", 1.0, f"Latest close {last_close:.4f} is inside channel bounds {float(lower[-1]):.4f}-{float(upper[-1]):.4f}."),
            EvidenceItem("parallel_width", f"{width:.4f}", width, "Parallel boundary width set from the recent high/low envelope."),
            EvidenceItem("violation_rate", f"{violation_rate:.2f}", 1 - violation_rate, "Share of recent closes outside the channel."),
        ]
        return TrendChannel(f"{direction}_two_pivot_channel_{len(frame)}", direction, round(float(slope), 8), round(float(intercept), 6), round(float(width), 6), round(float(score), 2), quality, global_x.tolist(), mid.tolist(), upper.tolist(), lower.tolist(), color, evidence)

    def _candidate_channels(candidate_pivots: list[Pivot], pivot_size: int) -> list[TrendChannel]:
        visible_pivots = [p for p in candidate_pivots if p.index >= offset]
        lows = [p for p in visible_pivots if p.kind == "low"][-8:]
        highs = [p for p in visible_pivots if p.kind == "high"][-8:]
        channels: list[TrendChannel] = []
        for points, direction in [(lows, "up"), (highs, "down")]:
            for first_idx in range(len(points)):
                for second_idx in range(first_idx + 1, len(points)):
                    channel = _candidate(direction, [points[first_idx], points[second_idx]], pivot_size)
                    if channel is not None:
                        channels.append(channel)
        return channels

    for pivot_size, candidate_pivots in [(15, primary_pivots), (7, detect_pivots(frame, left=7, right=7)), (3, detect_pivots(frame, left=3, right=3))]:
        channels = _candidate_channels(candidate_pivots, pivot_size)
        if channels:
            return max(channels, key=lambda channel: channel.score)

    return TrendChannel("channel_rejected", "flat", 0.0, 0.0, 0.0, 0.0, "rejected", rejection_reason="No two-pivot channel at pivot size 15, fallback size 7, or active-breakout size 3 contained the latest close.")
def detect_horizontal_levels(frame: pd.DataFrame, pivots: list[Pivot] | None = None, max_levels: int = 6) -> list[HorizontalLevel]:
    pivots = pivots or detect_pivots(frame)
    if not pivots:
        return []
    tolerance = max(float((frame["high"] - frame["low"]).tail(80).median()) * 1.5, float(frame["close"].iloc[-1]) * 0.001, 1e-9)
    levels: list[HorizontalLevel] = []
    for kind in ["support", "resistance"]:
        source_kind = "low" if kind == "support" else "high"
        prices = sorted([p.price for p in pivots if p.kind == source_kind])
        clusters: list[list[float]] = []
        for price in prices:
            if not clusters or abs(price - np.mean(clusters[-1])) > tolerance:
                clusters.append([price])
            else:
                clusters[-1].append(price)
        for cluster in clusters:
            price = float(np.mean(cluster))
            touches = len(cluster)
            confidence = min(1.0, touches / 4 + 0.15)
            levels.append(HorizontalLevel(round(price, 6), kind, round(confidence, 3), touches, "volatility_clustered_pivots"))
    return sorted(levels, key=lambda z: (z.confidence, z.touches), reverse=True)[:max_levels]


def detect_support_resistance(frame: pd.DataFrame, max_zones: int = 3) -> pd.DataFrame:
    levels = detect_horizontal_levels(frame, max_levels=max_zones * 2)
    return pd.DataFrame([asdict(level) for level in levels]) if levels else pd.DataFrame(columns=["kind", "price", "touches", "confidence", "source"])


def fit_trend_channel(frame: pd.DataFrame, window: int = 96) -> dict[str, object]:
    channel = build_parallel_channel(frame, window=window)
    return asdict(channel)


def classify_structure(symbol: str, profile: str, frame: pd.DataFrame):
    from intraday_trend_navigator.analysis.indicators import add_indicators
    from intraday_trend_navigator.analysis.models import StructureReport
    if "atr14" not in frame.columns:
        frame = add_indicators(frame)
    if len(frame) < 30:
        return StructureReport(symbol, profile, "no-trade structure", "uncertain", 0.0, 0.0, 0.0, 0, ["Not enough candles for structure classification."])
    close = frame["close"].astype(float)
    recent_close = close.tail(30)
    if len(recent_close) < 10:
        return StructureReport(symbol, profile, "manual review", "uncertain", 0.0, 0.0, 0.0, 20, ["Price history is incomplete."])
    x = np.arange(len(recent_close), dtype=float)
    price_slope = float(np.polyfit(x, recent_close.to_numpy(dtype=float), 1)[0])
    slope = price_slope / max(abs(float(recent_close.iloc[-1])), 1e-9)
    atr_value = float(frame["atr14"].dropna().iloc[-1]) if frame["atr14"].notna().any() else 0.0
    atr_percent = atr_value / max(float(close.iloc[-1]), 1e-9)
    recent = frame.tail(30)
    range_percent = float((recent["high"].max() - recent["low"].min()) / max(float(close.iloc[-1]), 1e-9))
    channel = build_parallel_channel(frame)
    notes: list[str] = []
    if range_percent < 0.018 and abs(slope) < 0.0012:
        classification, direction, score = "compression", "flat", 64
        notes.append("Range and recent price slope are compressed.")
    elif atr_percent > 0.035 and channel.direction in {"up", "down"}:
        classification, direction, score = "volatility expansion", channel.direction, 68
        notes.append("ATR is elevated and channel direction is defined.")
    elif channel.direction == "up" and slope > 0:
        classification, direction, score = "uptrend", "up", int(max(60, channel.score))
        notes.append("Rising channel and recent price slope support an uptrend read.")
    elif channel.direction == "down" and slope < 0:
        classification, direction, score = "downtrend", "down", int(max(60, channel.score))
        notes.append("Declining channel and recent price slope support a downtrend read.")
    elif range_percent < 0.032:
        classification, direction, score = "range", "flat", 55
        notes.append("Recent candles remain in a tradable balance area.")
    else:
        classification, direction, score = "transition", "uncertain", 38
        notes.append("Structure is mixed; treat as transition until new acceptance appears.")
    return StructureReport(symbol, profile, classification, direction, round(slope, 6), round(atr_percent, 5), round(range_percent, 5), int(np.clip(score, 0, 100)), notes)








