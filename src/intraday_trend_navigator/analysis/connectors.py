from __future__ import annotations

import json
import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

from intraday_trend_navigator.config.profiles import LEGACY_PROFILE_ALIASES, TIMEFRAME_PROFILES
from intraday_trend_navigator.config.settings import AppSettings, load_settings
from intraday_trend_navigator.config.symbols import infer_asset_class, normalize_symbol
from intraday_trend_navigator.utils.files import ensure_dir, safe_symbol_token

APP_USER_AGENT = "AIIntradayTrendNavigator/0.1"


class DataConnector(ABC):
    name = "base"

    @abstractmethod
    def load_ohlcv(self, symbol: str, profile_key: str) -> pd.DataFrame:
        raise NotImplementedError


def canonical_profile_key(profile_key: str) -> str:
    return LEGACY_PROFILE_ALIASES.get(profile_key, profile_key)


class SampleDataConnector(DataConnector):
    """Deterministic offline educational sample-data connector."""

    name = "sample"

    def __init__(self, sample_dir: str | Path = "data/samples") -> None:
        self.sample_dir = Path(sample_dir)

    def load_ohlcv(self, symbol: str, profile_key: str) -> pd.DataFrame:
        profile_key = canonical_profile_key(profile_key)
        profile = TIMEFRAME_PROFILES[profile_key]
        normalized = normalize_symbol(symbol)
        path = self.sample_dir / f"{safe_symbol_token(normalized)}_{profile.key}_{profile.interval}_{profile.period}.csv"
        if not path.exists():
            frame = self._generate_sample(normalized, profile_key)
            ensure_dir(path.parent)
            frame.reset_index().to_csv(path, index=False)
        frame = pd.read_csv(path)
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True, errors="coerce")
        frame = frame.dropna(subset=["timestamp", "open", "high", "low", "close"])
        frame = frame.set_index("timestamp")
        frame.index.name = "timestamp"
        source = "SYNTHETIC_SAMPLE educational OHLCV"
        frame.attrs.update({"source": source, "symbol": normalized, "profile_key": profile_key, "cache_used": False, "is_synthetic": True})
        if "symbol" not in frame.columns:
            frame["symbol"] = normalized
        if "source" not in frame.columns:
            frame["source"] = source
        if "is_synthetic" not in frame.columns:
            frame["is_synthetic"] = True
        return frame

    def _generate_sample(self, symbol: str, profile_key: str) -> pd.DataFrame:
        profile = TIMEFRAME_PROFILES[profile_key]
        freq = {"30m": "30min", "15m": "15min", "5m": "5min"}[profile.interval]
        counts = {"30m": 90, "15m": 160, "5m": 240}
        n = counts[profile.interval]
        seed = sum(ord(ch) for ch in symbol + profile_key)
        rng = np.random.default_rng(seed)
        start = pd.Timestamp("2026-06-01 13:30", tz="UTC")
        index = pd.date_range(start, periods=n, freq=freq)
        base = {"SPY": 540, "ES=F": 5400, "CL=F": 78, "EURUSD=X": 1.085, "BTC-USD": 68000}.get(symbol, 100.0 + seed % 80)
        x = np.arange(n)
        regime = np.piecewise(
            x,
            [x < n * 0.20, (x >= n * 0.20) & (x < n * 0.45), (x >= n * 0.45) & (x < n * 0.70), x >= n * 0.70],
            [0.0, 0.035, 0.010, -0.020],
        )
        wave = np.sin(x / max(n / 9, 1)) * 0.006
        noise = rng.normal(0, 0.0025, n).cumsum()
        close = base * (1 + regime + wave + noise)
        open_ = np.r_[close[0], close[:-1]] * (1 + rng.normal(0, 0.0007, n))
        spread = np.maximum(abs(close - open_), base * (0.0015 + rng.random(n) * 0.0025))
        high = np.maximum(open_, close) + spread * (0.35 + rng.random(n))
        low = np.minimum(open_, close) - spread * (0.35 + rng.random(n))
        volume = np.maximum(100, (rng.lognormal(10, 0.35, n) * (1 + np.abs(np.gradient(close)) / max(base * 0.001, 1e-9))).astype(int))
        frame = pd.DataFrame({"timestamp": index, "open": open_, "high": high, "low": low, "close": close, "volume": volume})
        frame["symbol"] = symbol
        frame["market"] = infer_asset_class(symbol)
        frame["source"] = "SYNTHETIC_SAMPLE educational OHLCV"
        frame["is_regular_session"] = True
        frame["is_extended_session"] = False
        frame["is_synthetic"] = True
        frame["interval"] = profile.yahoo_interval
        return frame.set_index("timestamp")


class YahooDemoConnector(DataConnector):
    name = "demo_yahoo"

    def __init__(self, cache_dir: str | Path = "data/market_cache") -> None:
        self.cache_dir = Path(cache_dir)

    def load_ohlcv(self, symbol: str, profile_key: str) -> pd.DataFrame:
        profile_key = canonical_profile_key(profile_key)
        asset_class = infer_asset_class(symbol)
        errors: list[str] = []
        try:
            frame = self._download_yahoo_chart(symbol, profile_key)
            frame = self._filter_regular_session(frame, asset_class)
            frame.attrs["asset_class"] = asset_class
            self._write_cache(frame, symbol, profile_key, asset_class)
            return frame
        except Exception as exc:
            errors.append(f"Yahoo Finance chart API: {exc}")
            time.sleep(0.2)
        cached = self._read_cache(symbol, profile_key, asset_class)
        if cached is not None:
            cached.attrs["asset_class"] = asset_class
            cached.attrs["download_errors"] = errors
            return cached
        raise RuntimeError(f"Data unavailable for {symbol} {profile_key}. Yahoo download failed and no cached CSV was found. Details: {'; '.join(errors)}")

    def _cache_paths(self, symbol: str, profile_key: str) -> tuple[Path, Path]:
        profile = TIMEFRAME_PROFILES[profile_key]
        stem = f"{safe_symbol_token(symbol)}_{profile.key}_{profile.yahoo_interval}_{profile.period}"
        return self.cache_dir / f"{stem}.csv", self.cache_dir / f"{stem}.json"

    def _download_yahoo_chart(self, symbol: str, profile_key: str) -> pd.DataFrame:
        profile = TIMEFRAME_PROFILES[profile_key]
        encoded = quote(symbol, safe="")
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded}?range={profile.period}&interval={profile.yahoo_interval}&includePrePost=false&events=history"
        request = Request(url, headers={"User-Agent": APP_USER_AGENT})
        with urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
        error = payload.get("chart", {}).get("error")
        if error:
            raise ValueError(str(error))
        result = payload.get("chart", {}).get("result") or []
        if not result:
            raise ValueError(f"Yahoo returned no chart result for {symbol}.")
        chart = result[0]
        timestamps = chart.get("timestamp") or []
        if not timestamps:
            raise ValueError(f"Yahoo returned no timestamps for {symbol} {profile.period} {profile.yahoo_interval}.")
        quote_data = chart["indicators"]["quote"][0]
        frame = pd.DataFrame({"open": quote_data.get("open", []), "high": quote_data.get("high", []), "low": quote_data.get("low", []), "close": quote_data.get("close", []), "volume": quote_data.get("volume", [])}, index=pd.to_datetime(timestamps, unit="s", utc=True))
        timezone_name = chart.get("meta", {}).get("exchangeTimezoneName")
        if timezone_name:
            try:
                frame.index = frame.index.tz_convert(timezone_name)
            except Exception:
                pass
        frame.index.name = "timestamp"
        frame = frame.dropna(subset=["open", "high", "low", "close"])
        if frame.empty:
            raise ValueError(f"Yahoo returned only empty candles for {symbol}.")
        source = "Yahoo Finance chart API demo connector"
        frame["symbol"] = symbol
        frame["interval"] = profile.yahoo_interval
        frame["source"] = source
        frame["is_synthetic"] = False
        frame.attrs.update({"source": source, "symbol": symbol, "profile_key": profile_key, "cache_used": False, "is_synthetic": False})
        return frame

    def _filter_regular_session(self, frame: pd.DataFrame, asset_class: str) -> pd.DataFrame:
        if frame.empty or asset_class not in {"stock", "etf"}:
            return frame
        index = frame.index.tz_localize("UTC") if frame.index.tz is None else frame.index
        eastern = index.tz_convert("America/New_York")
        mask = (eastern.time >= pd.Timestamp("09:30").time()) & (eastern.time <= pd.Timestamp("16:00").time())
        filtered = frame.loc[mask].copy()
        filtered.index = eastern[mask]
        filtered.index.name = "timestamp"
        filtered.attrs.update(frame.attrs)
        return filtered

    def _write_cache(self, frame: pd.DataFrame, symbol: str, profile_key: str, asset_class: str) -> None:
        if frame.empty:
            return
        csv_path, metadata_path = self._cache_paths(symbol, profile_key)
        ensure_dir(csv_path.parent)
        frame.reset_index().to_csv(csv_path, index=False)
        metadata_path.write_text(json.dumps({"symbol": symbol, "profile_key": profile_key, "asset_class": asset_class, "source": frame.attrs.get("source", "Yahoo Finance chart API demo connector"), "cached_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "rows": len(frame), "first_timestamp": frame.index[0].isoformat(), "last_timestamp": frame.index[-1].isoformat()}, indent=2), encoding="utf-8")

    def _read_cache(self, symbol: str, profile_key: str, asset_class: str) -> pd.DataFrame | None:
        csv_path, metadata_path = self._cache_paths(symbol, profile_key)
        if not csv_path.exists():
            return None
        frame = pd.read_csv(csv_path)
        if frame.empty or not {"timestamp", "open", "high", "low", "close"}.issubset(frame.columns):
            return None
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True, errors="coerce")
        frame = frame.dropna(subset=["timestamp", "open", "high", "low", "close"])
        if frame.empty:
            return None
        frame = frame.set_index("timestamp")
        frame = self._filter_regular_session(frame, asset_class)
        metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
        source = f"cached CSV from {metadata.get('source', 'Yahoo Finance chart API demo connector')}"
        profile = TIMEFRAME_PROFILES[profile_key]
        frame.attrs.update({"source": source, "cache_path": str(csv_path), "cache_used": True, "symbol": symbol, "profile_key": profile_key, "is_synthetic": False})
        if "symbol" not in frame.columns:
            frame["symbol"] = symbol
        if "interval" not in frame.columns:
            frame["interval"] = profile.yahoo_interval
        if "source" not in frame.columns:
            frame["source"] = source
        if "is_synthetic" not in frame.columns:
            frame["is_synthetic"] = False
        return frame


class CommercialDataConnector(DataConnector):
    name = "commercial_provider"

    def __init__(self, provider_name: str = "", api_key: str = "", base_url: str = "") -> None:
        self.provider_name = provider_name
        self.api_key = api_key
        self.base_url = base_url

    def load_ohlcv(self, symbol: str, profile_key: str) -> pd.DataFrame:
        raise NotImplementedError("CommercialDataConnector is a placeholder. Configure a licensed market-data provider and return the required OHLCV schema.")


def get_data_connector(settings: AppSettings | None = None) -> DataConnector:
    active = settings or load_settings()
    connector_name = active.data_connector.strip().lower()
    if connector_name in {"sample", "bundled_sample", "offline"}:
        return SampleDataConnector(sample_dir=active.sample_data_dir)
    if connector_name in {"demo_yahoo", "yahoo_demo", "yahoo"}:
        return YahooDemoConnector(cache_dir=active.market_data_cache_dir)
    if connector_name in {"commercial_provider", "commercial"}:
        return CommercialDataConnector(active.commercial_provider_name, active.commercial_provider_api_key, active.commercial_provider_base_url)
    raise ValueError(f"Unknown DATA_CONNECTOR value: {active.data_connector}")
