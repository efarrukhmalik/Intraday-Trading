from __future__ import annotations

import numpy as np
import pandas as pd


def build_baseline_forecast(frame: pd.DataFrame, steps: int = 12) -> pd.DataFrame:
    """Build a compact intraday scenario path.

    The app uses a transparent statistical scenario, not a trained predictive
    model. The band is intentionally tight enough for day-trading review while
    still widening as the projection moves away from the current candle.
    """

    close = frame["close"].dropna()
    if len(close) < 10:
        raise ValueError("Not enough close data for a baseline scenario forecast.")
    returns = close.pct_change().dropna().tail(48)
    drift = float(np.clip(returns.mean(), -0.0009, 0.0009)) if not returns.empty else 0.0
    vol = float(np.clip(returns.std(), 0.0004, 0.0035)) if not returns.empty else 0.0004
    last = float(close.iloc[-1])
    x = np.arange(1, steps + 1)
    median = last * np.cumprod(np.full(steps, 1 + drift))
    band = last * vol * np.sqrt(x) * 0.85
    forecast = pd.DataFrame(
        {
            "step": x,
            "median": median,
            "low": median - band,
            "high": median + band,
        }
    )
    forecast["direction"] = forecast_direction(last, float(forecast["median"].iloc[-1]))
    return forecast


def forecast_direction(start: float, end: float) -> str:
    change = (end - start) / max(abs(start), 1e-9)
    if change > 0.004:
        return "up"
    if change < -0.004:
        return "down"
    return "sideways"
