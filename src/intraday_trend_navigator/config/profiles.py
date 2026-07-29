from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TimeframeProfile:
    key: str
    label: str
    interval: str
    period: str
    yahoo_interval: str
    purpose: str


TIMEFRAME_PROFILES: dict[str, TimeframeProfile] = {
    "trend_map": TimeframeProfile(
        key="trend_map",
        label="Trend Map",
        interval="30m",
        period="5d",
        yahoo_interval="30m",
        purpose="Five-day trend map with dominant and prior channels, horizontal levels, gaps, and session context.",
    ),
    "active_setup": TimeframeProfile(
        key="active_setup",
        label="Active Setup",
        interval="15m",
        period="5d",
        yahoo_interval="15m",
        purpose="Five-day active setup with lifecycle, channel quality, remaining opportunity, and exhaustion evidence.",
    ),
    "trade_execution": TimeframeProfile(
        key="trade_execution",
        label="Trade Execution",
        interval="5m",
        period="2d",
        yahoo_interval="5m",
        purpose="Execution view with entry/wait zone, invalidation, midpoint, targets, and failed-trend evidence.",
    ),
}

LEGACY_PROFILE_ALIASES = {"structure": "trend_map", "setup": "active_setup", "execution": "trade_execution"}


