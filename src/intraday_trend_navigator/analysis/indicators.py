from __future__ import annotations

import numpy as np
import pandas as pd


def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(period, min_periods=period).mean()
    loss = (-delta.clip(upper=0)).rolling(period, min_periods=period).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def macd(close: pd.Series) -> pd.DataFrame:
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    line = ema12 - ema26
    signal = line.ewm(span=9, adjust=False).mean()
    return pd.DataFrame({"macd": line, "macd_signal": signal, "macd_histogram": line - signal})


def atr(frame: pd.DataFrame, period: int = 14) -> pd.Series:
    high_low = frame["high"] - frame["low"]
    high_close = (frame["high"] - frame["close"].shift()).abs()
    low_close = (frame["low"] - frame["close"].shift()).abs()
    true_range = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    return true_range.rolling(period, min_periods=max(2, period // 2)).mean()


def add_indicators(frame: pd.DataFrame) -> pd.DataFrame:
    metadata = dict(frame.attrs)
    out = frame.copy()
    out["rsi14"] = rsi(out["close"], 14)
    out = out.join(macd(out["close"]))
    out["atr14"] = atr(out, 14)
    typical = (out["high"] + out["low"] + out["close"]) / 3
    if "volume" in out.columns and out["volume"].fillna(0).sum() > 0:
        volume = out["volume"].fillna(0).astype(float)
        out["vwap"] = (typical * volume).cumsum() / volume.cumsum().replace(0, np.nan)
    else:
        out["vwap"] = typical.expanding(min_periods=1).mean()
    if "volume" in out.columns:
        out["volume_avg20"] = out["volume"].rolling(20, min_periods=5).mean()
    out.attrs.update(metadata)
    return out


def indicator_alignment(frame: pd.DataFrame) -> tuple[str, list[str]]:
    if frame.empty:
        return "mixed", ["No indicator rows were available."]
    latest = frame.iloc[-1]
    bullish = 0
    bearish = 0
    notes: list[str] = []
    if latest.get("macd", 0) > latest.get("macd_signal", 0):
        bullish += 1
        notes.append("MACD is above its signal line.")
    else:
        bearish += 1
        notes.append("MACD is below or mixed versus its signal line.")
    rsi_value = latest.get("rsi14", np.nan)
    if rsi_value > 65:
        bullish += 1
        notes.append("RSI shows strong upside momentum; check extension risk.")
    elif rsi_value < 35:
        bearish += 1
        notes.append("RSI shows downside pressure; check stretched conditions.")
    else:
        notes.append("RSI is balanced.")
    if bullish > bearish:
        return "bullish", notes
    if bearish > bullish:
        return "bearish", notes
    return "mixed", notes



