import io
import json

import pandas as pd
import pytest

from intraday_trend_navigator.analysis import connectors
from intraday_trend_navigator.analysis.forecasting import build_baseline_forecast
from intraday_trend_navigator.config.settings import AppSettings


def test_flat_prices_produce_flat_center_and_widening_band():
    frame = pd.DataFrame({"close": [100.0] * 50})
    path = build_baseline_forecast(frame)
    assert len(path) == 12
    assert path["median"].eq(100).all()
    assert path["direction"].eq("sideways").all()
    assert path["high"].iloc[0] == pytest.approx(100.034)
    assert path["low"].iloc[3] == pytest.approx(99.932)


def test_connector_selection_is_explicit():
    assert isinstance(connectors.get_data_connector(AppSettings()), connectors.SampleDataConnector)
    provider = connectors.get_data_connector(AppSettings(data_connector="commercial"))
    assert isinstance(provider, connectors.CommercialDataConnector)
    with pytest.raises(NotImplementedError):
        provider.load_ohlcv("SPY", "active_setup")


def test_yahoo_parses_fixture_then_uses_local_cache(tmp_path, monkeypatch):
    settings = AppSettings(data_connector="yahoo", market_data_cache_dir=str(tmp_path))
    provider = connectors.get_data_connector(settings)
    quote = {"open": [100], "high": [102], "low": [99], "close": [101], "volume": [300]}
    stamp = int(pd.Timestamp("2026-06-01 14:00", tz="UTC").timestamp())
    result = {"timestamp": [stamp], "indicators": {"quote": [quote]}}
    data = json.dumps({"chart": {"result": [result]}}).encode()

    def response(request, timeout):
        assert "/chart/SPY?" in request.full_url
        return io.BytesIO(data)

    monkeypatch.setattr(connectors, "urlopen", response)
    first = provider.load_ohlcv("SPY", "active_setup")
    assert not first.attrs["cache_used"]
    assert first["close"].tolist() == [101]

    def offline(request, timeout):
        raise OSError("offline")

    monkeypatch.setattr(connectors, "urlopen", offline)
    cached = provider.load_ohlcv("SPY", "active_setup")
    assert cached.attrs["cache_used"]
    assert cached["close"].tolist() == [101]
