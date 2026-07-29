from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Rectangle

from intraday_trend_navigator.utils.files import ensure_dir


def _format_x_labels(ax: plt.Axes, frame: pd.DataFrame) -> None:
    if frame.empty:
        return
    positions = np.linspace(0, len(frame) - 1, min(6, len(frame))).astype(int)
    labels = [frame.index[i].strftime("%m-%d %H:%M") if hasattr(frame.index[i], "strftime") else str(frame.index[i]) for i in positions]
    ax.set_xticks(positions)
    ax.set_xticklabels(labels, rotation=25, ha="right")


def _value(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _as_rows(levels: Any) -> list[Any]:
    if levels is None:
        return []
    if isinstance(levels, pd.DataFrame):
        return [row.to_dict() for _, row in levels.iterrows()]
    return list(levels)



def _price_axis_limits(plot_frame: pd.DataFrame) -> tuple[float, float] | None:
    if plot_frame.empty or not {"high", "low"}.issubset(plot_frame.columns):
        return None
    lows = plot_frame["low"].dropna()
    highs = plot_frame["high"].dropna()
    if lows.empty or highs.empty:
        return None
    low = float(lows.min())
    high = float(highs.max())
    if not np.isfinite(low) or not np.isfinite(high):
        return None
    span = high - low
    if span <= 0:
        span = max(abs(high) * 0.01, 1.0)
    pad = span * 0.10
    return low - pad, high + pad


def _center_price_axis(ax: plt.Axes, plot_frame: pd.DataFrame) -> None:
    limits = _price_axis_limits(plot_frame)
    if limits is None:
        return
    ax.set_ylim(*limits)

def _channel_slope_direction(channel: Any) -> str:
    slope = _value(channel, "slope")
    if slope is not None:
        slope_value = float(slope)
        if slope_value > 0:
            return "up"
        if slope_value < 0:
            return "down"
    mid = _value(channel, "mid", [])
    if mid and len(mid) >= 2:
        change = float(mid[-1]) - float(mid[0])
        if change > 0:
            return "up"
        if change < 0:
            return "down"
    return str(_value(channel, "direction", "flat"))


def _channel_color(channel: Any) -> str:
    direction = _channel_slope_direction(channel)
    if direction == "up":
        return "#159947"
    if direction == "down":
        return "#d9362b"
    return "#3b82f6"


def _draw_candles(ax: plt.Axes, frame: pd.DataFrame) -> None:
    candle_width = 0.62
    for idx, (_, row) in enumerate(frame.iterrows()):
        open_price = float(row["open"])
        high = float(row["high"])
        low = float(row["low"])
        close = float(row["close"])
        color = "#159947" if close >= open_price else "#d9362b"
        ax.vlines(idx, low, high, color=color, linewidth=1.0, alpha=0.95)
        body_low = min(open_price, close)
        body_height = max(abs(close - open_price), 1e-6)
        ax.add_patch(Rectangle((idx - candle_width / 2, body_low), candle_width, body_height, color=color, alpha=0.9))


def _draw_channel(ax: plt.Axes, frame: pd.DataFrame, plot_frame: pd.DataFrame, channel: Any) -> None:
    if not channel or not _value(channel, "mid"):
        return
    quality = str(_value(channel, "quality", "weak"))
    if quality not in {"valid", "weak"}:
        return
    source_x = np.array(_value(channel, "x", []), dtype=float)
    offset = max(0, len(frame) - len(plot_frame))
    mask = source_x >= offset
    if not mask.any():
        return
    x = source_x[mask] - offset
    color = _channel_color(channel)
    direction = _channel_slope_direction(channel)
    if direction == "down":
        line_specs = [
            ("upper", "-", 1.7, 0.95, "Trendline"),
            ("mid", ":", 1.35, 0.82, "Midpoint"),
            ("lower", "-", 1.7, 0.95, "Parallel"),
        ]
    elif direction == "up":
        line_specs = [
            ("upper", "-", 1.7, 0.95, "Parallel"),
            ("mid", ":", 1.35, 0.82, "Midpoint"),
            ("lower", "-", 1.7, 0.95, "Trendline"),
        ]
    else:
        line_specs = [
            ("upper", "-", 1.4, 0.75, "Upper"),
            ("mid", ":", 1.2, 0.7, "Midpoint"),
            ("lower", "-", 1.4, 0.75, "Lower"),
        ]
    for key, linestyle, width, alpha, label in line_specs:
        y_values = _value(channel, key, [])
        if not y_values:
            continue
        y = np.array(y_values, dtype=float)[mask]
        ax.plot(x, y, color=color, linestyle=linestyle, linewidth=width, alpha=alpha, label=label)


def _visible_channel_bounds(frame: pd.DataFrame, plot_frame: pd.DataFrame, channel: Any) -> tuple[float, float] | None:
    if not channel or not _value(channel, "mid"):
        return None
    if str(_value(channel, "quality", "weak")) not in {"valid", "weak"}:
        return None
    source_x = np.array(_value(channel, "x", []), dtype=float)
    offset = max(0, len(frame) - len(plot_frame))
    mask = source_x >= offset
    if not mask.any():
        return None
    values: list[float] = []
    for key in ["upper", "mid", "lower"]:
        y_values = _value(channel, key, [])
        if not y_values:
            continue
        y = np.array(y_values, dtype=float)[mask]
        values.extend(float(value) for value in y if np.isfinite(value))
    if not values:
        return None
    return min(values), max(values)

def _draw_levels(ax: plt.Axes, levels: Any) -> None:
    for level in _as_rows(levels):
        kind = str(_value(level, "kind", "level"))
        price = _value(level, "price")
        if price is None:
            continue
        color = "#177245" if kind == "support" else "#b42318"
        ax.axhline(float(price), color=color, linestyle=":", linewidth=1.0, alpha=0.8)


def _draw_fibs(ax: plt.Axes, fibs: Any, frame: pd.DataFrame, plot_frame: pd.DataFrame, channel: Any = None) -> None:
    if not fibs:
        return
    visible_limits = _price_axis_limits(plot_frame)
    if visible_limits is None:
        return
    visible_low, visible_high = visible_limits
    channel_bounds = _visible_channel_bounds(frame, plot_frame, channel)
    if channel_bounds is not None:
        channel_low, channel_high = channel_bounds
        visible_span = max(visible_high - visible_low, 1e-9)
        channel_span = max(channel_high - channel_low, 1e-9)
        margin = max(visible_span * 0.08, channel_span * 0.25)
        visible_low = max(visible_low, channel_low - margin)
        visible_high = min(visible_high, channel_high + margin)
    levels = list(_value(fibs, "retracements", [])) + list(_value(fibs, "extensions", []))
    x_right = ax.get_xlim()[1]
    for level in levels:
        price = _value(level, "price")
        ratio = _value(level, "ratio", 0)
        level_type = str(_value(level, "level_type", "fib"))
        if price is None:
            continue
        ratio_value = float(ratio)
        price_value = float(price)
        if not visible_low <= price_value <= visible_high:
            continue
        color = "#7c3aed" if level_type == "retracement" else "#0f766e"
        linestyle = "-." if ratio_value in {0.5, 1.0} else ":"
        suffix = "Fib" if level_type == "retracement" else "Ext"
        label = f"{ratio_value * 100:.0f}% {suffix}"
        ax.axhline(price_value, color=color, linestyle=linestyle, linewidth=0.85, alpha=0.48)
        ax.text(
            x_right,
            price_value,
            f" {label}",
            va="center",
            fontsize=7,
            color=color,
            alpha=0.92,
            bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.70, "pad": 0.6},
        )


def _draw_decision_levels(ax: plt.Axes, decision_panel: Any) -> None:
    if not decision_panel:
        return
    levels = [
        ("Invalidation", _value(decision_panel, "structural_invalidation"), "#111827", ":"),
        ("Target 1", _value(decision_panel, "first_target"), "#f97316", "--"),
        ("Target 2", _value(decision_panel, "primary_target"), "#f97316", "--"),
    ]
    x_right = ax.get_xlim()[1]
    for label, price, color, linestyle in levels:
        if price is None:
            continue
        ax.axhline(float(price), color=color, linestyle=linestyle, linewidth=1.0, alpha=0.85)
        ax.text(x_right, float(price), f" {label}", va="center", fontsize=7, color=color)



def _draw_trade_plan(ax: plt.Axes, trade_plan: dict[str, object] | None) -> None:
    if not trade_plan:
        return
    side = str(trade_plan.get("side", "")).lower()
    direction = str(trade_plan.get("direction", "")).lower()
    entry_label = "Go Short" if side == "short" or direction == "down" else "Go Long"
    levels = [
        (entry_label, trade_plan.get("entry"), "#2563eb", "-"),
        ("Stop", trade_plan.get("stop"), "#dc2626", "--"),
        ("Target", trade_plan.get("target"), "#16a34a", "--"),
    ]
    x_right = ax.get_xlim()[1]
    for label, price, color, linestyle in levels:
        if price is None:
            continue
        price_value = float(price)
        ax.axhline(price_value, color=color, linestyle=linestyle, linewidth=1.35, alpha=0.95, label=label)
        ax.text(x_right, price_value, f" {label}", va="center", fontsize=8, color=color, fontweight="bold", bbox={"facecolor": "white", "edgecolor": color, "alpha": 0.78, "boxstyle": "round,pad=0.18"})
def _draw_forecast(ax: plt.Axes, plot_frame: pd.DataFrame, forecast: pd.DataFrame | None) -> None:
    if forecast is None or forecast.empty or "median" not in forecast:
        return
    start_x = len(plot_frame) - 1
    fx = np.arange(start_x, start_x + len(forecast))
    ax.axvline(start_x, color="#9ca3af", linestyle=":", linewidth=1.0)
    ax.plot(fx, forecast["median"], color="#f97316", linestyle="--", linewidth=1.8, label="Forecast")
    if {"low", "high"}.issubset(forecast.columns):
        ax.fill_between(fx, forecast["low"].to_numpy(float), forecast["high"].to_numpy(float), color="#f97316", alpha=0.10)


def plot_candlestick(
    frame: pd.DataFrame,
    output_path: str | Path,
    title: str,
    zones: Any = None,
    channel: Any = None,
    fibs: Any = None,
    decision_panel: Any = None,
    forecast: pd.DataFrame | None = None,
    watermark: str = "",
    trade_plan: dict[str, object] | None = None,
) -> Path:
    target = Path(output_path)
    ensure_dir(target.parent)
    plot_frame = frame.tail(180).copy()
    fig, ax = plt.subplots(figsize=(10.5, 7.0), dpi=160, facecolor="white")
    ax.set_facecolor("white")
    _draw_candles(ax, plot_frame)

    for column, color, label in [("vwap", "#f59e0b", "VWAP")]:
        if column in plot_frame:
            ax.plot(range(len(plot_frame)), plot_frame[column], color=color, linewidth=1.1, label=label)

    _draw_channel(ax, frame, plot_frame, channel)
    _draw_levels(ax, zones)
    _center_price_axis(ax, plot_frame)
    _draw_fibs(ax, fibs, frame, plot_frame, channel)
    _draw_forecast(ax, plot_frame, forecast)
    if trade_plan:
        _draw_trade_plan(ax, trade_plan)
    else:
        _draw_decision_levels(ax, decision_panel)
    _center_price_axis(ax, plot_frame)
    _format_x_labels(ax, plot_frame)
    ax.set_title(title, loc="left", fontsize=13, fontweight="bold")
    ax.set_ylabel("Price")
    ax.grid(False)
    if watermark:
        ax.text(0.5, 0.5, watermark, transform=ax.transAxes, ha="center", va="center", fontsize=22, color="#9ca3af", alpha=0.18, fontweight="bold")
    handles, labels = ax.get_legend_handles_labels()
    if handles:
        ax.legend(loc="best", fontsize=7, frameon=False, ncol=2)
    fig.tight_layout()
    fig.savefig(target)
    plt.close(fig)
    return target


def plot_forecast_overlay(
    frame: pd.DataFrame,
    forecast: pd.DataFrame,
    output_path: str | Path,
    title: str,
    channel: Any = None,
    watermark: str = "",
) -> Path:
    target = Path(output_path)
    ensure_dir(target.parent)
    plot_frame = frame.tail(120).copy()
    fig, ax = plt.subplots(figsize=(10.5, 6.0), dpi=160, facecolor="white")
    ax.set_facecolor("white")
    x = np.arange(len(plot_frame))
    ax.plot(x, plot_frame["close"], color="#1f2937", linewidth=1.4, label="Close")
    _draw_channel(ax, frame, plot_frame, channel)
    _draw_forecast(ax, plot_frame, forecast)
    _center_price_axis(ax, plot_frame)
    _format_x_labels(ax, plot_frame)
    ax.set_title(title, loc="left", fontsize=13, fontweight="bold")
    ax.set_ylabel("Price")
    ax.grid(False)
    if watermark:
        ax.text(0.5, 0.5, watermark, transform=ax.transAxes, ha="center", va="center", fontsize=20, color="#9ca3af", alpha=0.18, fontweight="bold")
    handles, labels = ax.get_legend_handles_labels()
    if handles:
        ax.legend(loc="best", fontsize=7, frameon=False, ncol=2)
    fig.tight_layout()
    fig.savefig(target)
    plt.close(fig)
    return target










