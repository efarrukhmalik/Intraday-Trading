from __future__ import annotations

from pathlib import Path

import pandas as pd

from intraday_trend_navigator.analysis.connectors import DataConnector, get_data_connector
from intraday_trend_navigator.config.settings import load_settings


def load_market_data(
    symbol: str,
    profile_key: str,
    cache_dir: str | Path | None = None,
    connector: DataConnector | None = None,
) -> pd.DataFrame:
    """Load one timeframe independently through the configured connector."""

    if connector is not None:
        return connector.load_ohlcv(symbol, profile_key)
    settings = load_settings()
    if cache_dir is not None:
        settings = settings.__class__(
            data_connector=settings.data_connector,
            commercial_provider_name=settings.commercial_provider_name,
            commercial_provider_api_key=settings.commercial_provider_api_key,
            commercial_provider_base_url=settings.commercial_provider_base_url,
            market_data_cache_dir=str(cache_dir),
            sample_data_dir=settings.sample_data_dir,
            custom_model_adapters=settings.custom_model_adapters,
        )
    frame = get_data_connector(settings).load_ohlcv(symbol, profile_key)
    if not isinstance(frame, pd.DataFrame) or frame.empty:
        raise ValueError(f"No OHLCV rows returned for {symbol} {profile_key}.")
    required = {"open", "high", "low", "close"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"OHLCV frame for {symbol} {profile_key} is missing: {', '.join(sorted(missing))}")
    return frame.copy()
