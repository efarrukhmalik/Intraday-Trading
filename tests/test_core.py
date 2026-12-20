from __future__ import annotations

import json
import math
import os
from pathlib import Path
from unittest.mock import Mock
from zipfile import ZipFile

import matplotlib.pyplot as plt
import pandas as pd
import pytest

from intraday_trend_navigator.analysis.connectors import SampleDataConnector, get_data_connector
from intraday_trend_navigator.analysis.data_loader import load_market_data
from intraday_trend_navigator.analysis.engine import run_full_analysis
from intraday_trend_navigator.analysis.exhaustion import assess_exhaustion
from intraday_trend_navigator.analysis.fibonacci import build_fibonacci_analysis
from intraday_trend_navigator.analysis.forecasting import build_baseline_forecast
from intraday_trend_navigator.analysis.fusion import build_decision_panel, decision_panel_rows
from intraday_trend_navigator.analysis.lifecycle import assess_lifecycle
from intraday_trend_navigator.analysis.model_adapters import XGBoostLifecycleAdapter, adapter_for_chapter
from intraday_trend_navigator.analysis.models import LIFECYCLE_STATES, PERMITTED_ACTIONS, ModelRequest, Pivot
from intraday_trend_navigator.analysis.replay import replay_slice
from intraday_trend_navigator.analysis.risk_engine import calculate_risk
from intraday_trend_navigator.analysis.structure import build_parallel_channel, detect_horizontal_levels, detect_pivots
from intraday_trend_navigator.charts.charting import _center_price_axis, _channel_color, _draw_fibs, _draw_trade_plan
from intraday_trend_navigator.config.chapter_presets import CHAPTER_PRESETS, get_chapter_preset
from intraday_trend_navigator.config.profiles import TIMEFRAME_PROFILES
from intraday_trend_navigator.config.settings import load_settings
from intraday_trend_navigator.config.symbols import infer_asset_class, infer_market_profile
from intraday_trend_navigator.reports.report_writer import build_markdown_report, write_docx_report, write_json
from intraday_trend_navigator.utils.files import make_run_folder, safe_symbol_token


def sample_frame(rows: int = 120) -> pd.DataFrame:
    index = pd.date_range("2026-06-01 13:30", periods=rows, freq="15min", tz="UTC")
    closes = [100 + idx * 0.04 + math.sin(idx / 7.0) * 1.35 for idx in range(rows)]
    frame = pd.DataFrame(
        {
            "open": [value - 0.03 for value in closes],
            "high": [value + 0.28 for value in closes],
            "low": [value - 0.30 for value in closes],
            "close": closes,
            "volume": [1000 + idx * 3 for idx in range(rows)],
        },
        index=index,
    )
    frame.attrs["source"] = "test"
    frame.attrs["symbol"] = "SPY"
    return frame


def test_symbol_mapping() -> None:
    assert safe_symbol_token("EURUSD=X") == "EURUSD_X"
    assert infer_asset_class("SPY") == "etf"
    assert infer_asset_class("NVDA") == "stock"
    assert infer_asset_class("ES=F") == "futures"
    assert infer_asset_class("EURUSD=X") == "forex"
    assert infer_asset_class("BTC-USD") == "crypto"
    assert infer_market_profile("CL=F") == "cl_futures"
    assert infer_market_profile("BTC-USD") == "bitcoin"


def test_timeframes_are_independent(tmp_path) -> None:
    connector = SampleDataConnector(tmp_path)
    loaded = {key: connector.load_ohlcv("SPY", key) for key in TIMEFRAME_PROFILES}
    assert loaded["trend_map"].attrs["profile_key"] == "trend_map"
    assert loaded["active_setup"].attrs["profile_key"] == "active_setup"
    assert loaded["trade_execution"].attrs["profile_key"] == "trade_execution"
    assert len({len(frame) for frame in loaded.values()}) == 3


def test_synthetic_data_repeats_from_empty_directories(tmp_path) -> None:
    original = SampleDataConnector(tmp_path / "first")
    regenerated = SampleDataConnector(tmp_path / "second")
    for key, count, minutes in [("trend_map", 90, 30), ("active_setup", 160, 15), ("trade_execution", 240, 5)]:
        frame = original.load_ohlcv("ES=F", key)
        pd.testing.assert_frame_equal(frame, regenerated.load_ohlcv("ES=F", key), check_exact=True)
        assert len(frame) == count
        assert frame.index[1] - frame.index[0] == pd.Timedelta(minutes=minutes)
        assert frame.attrs["is_synthetic"] and frame["is_synthetic"].all()


def test_settings_precedence_without_environment_side_effects(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("MARKET_DATA_CACHE_DIR", raising=False)
    monkeypatch.delenv("COMMERCIAL_PROVIDER_API_KEY", raising=False)
    config = tmp_path / "appsettings.json"
    config.write_text('{"market_data_cache_dir": "json-cache"}', encoding="utf-8")
    assert load_settings(config).market_data_cache_dir == "json-cache"

    env_file = tmp_path / ".env"
    env_file.write_text('MARKET_DATA_CACHE_DIR="file-cache"\nCOMMERCIAL_PROVIDER_API_KEY=example-only\n', encoding="utf-8")
    settings = load_settings(config)
    assert settings.market_data_cache_dir == "file-cache"
    assert settings.commercial_provider_api_key == "example-only"
    assert "example-only" not in repr(settings)
    assert "COMMERCIAL_PROVIDER_API_KEY" not in os.environ
    assert "MARKET_DATA_CACHE_DIR" not in os.environ

    monkeypatch.setenv("MARKET_DATA_CACHE_DIR", "process-cache")
    assert load_settings(config).market_data_cache_dir == "process-cache"


def test_explicit_connector_receives_the_same_validation() -> None:
    empty_connector = Mock()
    empty_connector.load_ohlcv.return_value = pd.DataFrame()
    with pytest.raises(ValueError, match="No OHLCV rows"):
        load_market_data("SPY", "trend_map", connector=empty_connector)


def test_default_pivot_size_is_fifteen() -> None:
    pivots = detect_pivots(sample_frame(160))
    assert pivots
    assert all(pivot.confirmed_at_index == pivot.index + 15 for pivot in pivots)


def test_pivots_have_confirmation_index() -> None:
    pivots = detect_pivots(sample_frame(), left=2, right=2)
    assert pivots
    assert all(pivot.confirmed_at_index == pivot.index + 2 for pivot in pivots)
    assert all(pivot.confirmed_at_index < len(sample_frame()) for pivot in pivots)


def test_support_resistance_and_channel_validity() -> None:
    frame = sample_frame()
    pivots = detect_pivots(frame)
    levels = detect_horizontal_levels(frame, pivots)
    channel = build_parallel_channel(frame, pivots)
    assert levels
    assert channel.quality in {"valid", "weak", "rejected"}
    if channel.quality != "rejected":
        assert channel.direction in {"up", "down", "flat"}
        assert len(channel.mid) == len(channel.x)
        assert channel.color in {"#159947", "#d9362b", "#3b82f6"}




def test_parallel_channel_midpoint_is_centered() -> None:
    frame = sample_frame()
    pivots = detect_pivots(frame)
    channel = build_parallel_channel(frame, pivots)
    assert channel.upper
    assert channel.lower
    assert channel.mid
    for upper, mid, lower in zip(channel.upper, channel.mid, channel.lower):
        assert abs(mid - ((upper + lower) / 2)) < 1e-6
    if channel.direction == "up":
        assert channel.upper[-1] > channel.lower[-1]
    if channel.direction == "down":
        assert channel.upper[-1] > channel.lower[-1]




def test_accepted_channel_contains_last_close() -> None:
    frame = sample_frame(180)
    channel = build_parallel_channel(frame, detect_pivots(frame), window=120)
    assert channel.quality in {"valid", "weak", "rejected"}
    if channel.quality != "rejected":
        last_close = float(frame["close"].iloc[-1])
        assert float(channel.lower[-1]) <= last_close <= float(channel.upper[-1])
        assert any(item.label == "last_price_inside" and item.value == "true" for item in channel.evidence)


def test_channel_falls_back_to_pivot_size_seven() -> None:
    index = pd.date_range("2026-06-01 13:30", periods=100, freq="5min", tz="UTC")
    closes = [100 + idx * 0.03 + math.sin(idx / 8.0) for idx in range(100)]
    frame = pd.DataFrame(
        {
            "open": [value - 0.05 for value in closes],
            "high": [value + 0.20 for value in closes],
            "low": [value - 0.20 for value in closes],
            "close": closes,
            "volume": [1000] * 100,
        },
        index=index,
    )
    primary_pivots = detect_pivots(frame)
    fallback_pivots = detect_pivots(frame, left=7, right=7)
    assert len([pivot for pivot in primary_pivots if pivot.kind == "low"]) < 2
    assert len([pivot for pivot in fallback_pivots if pivot.kind == "low"]) >= 2
    channel = build_parallel_channel(frame, primary_pivots, window=100)
    assert channel.direction == "up"
    assert any(item.label == "pivot_size" and item.value == "7" for item in channel.evidence)

def test_up_channel_uses_two_confirmed_pivot_lows_and_covers_breakout_high() -> None:
    index = pd.date_range("2026-06-01 13:30", periods=80, freq="5min", tz="UTC")
    base = [50 + idx * 0.03 for idx in range(80)]
    base[-6:] = [52.7, 53.0, 53.4, 53.8, 54.2, 54.6]
    frame = pd.DataFrame(
        {
            "open": [value - 0.05 for value in base],
            "high": [value + 0.18 for value in base],
            "low": [value - 0.18 for value in base],
            "close": base,
            "volume": [1000] * 80,
        },
        index=index,
    )
    pivots = [
        Pivot(index[20].isoformat(), 20, 50.30, "low", 23, 1.0),
        Pivot(index[55].isoformat(), 55, 51.35, "low", 58, 1.0),
        Pivot(index[45].isoformat(), 45, 52.00, "high", 48, 1.0),
    ]
    channel = build_parallel_channel(frame, pivots, window=80)
    expected_slope = (51.35 - 50.30) / (55 - 20)
    assert channel.direction == "up"
    assert abs(channel.slope - expected_slope) < 1e-8
    assert max(channel.upper) >= float(frame["high"].tail(80).max())


def test_channel_color_follows_actual_slope() -> None:
    assert _channel_color({"direction": "down", "slope": 0.25}) == "#159947"
    assert _channel_color({"direction": "up", "slope": -0.25}) == "#d9362b"
    assert _channel_color({"direction": "flat", "mid": [100.0, 101.0]}) == "#159947"


def test_trade_plan_entry_label_shows_direction() -> None:
    fig, ax = plt.subplots()
    try:
        _draw_trade_plan(ax, {"side": "Long", "direction": "up", "entry": 100, "stop": 98, "target": 104})
        labels = {text.get_text().strip() for text in ax.texts}
        assert "Go Long" in labels
    finally:
        plt.close(fig)
    fig, ax = plt.subplots()
    try:
        _draw_trade_plan(ax, {"side": "Short", "direction": "down", "entry": 100, "stop": 102, "target": 96})
        labels = {text.get_text().strip() for text in ax.texts}
        assert "Go Short" in labels
    finally:
        plt.close(fig)


def test_chart_axis_uses_candle_range_with_ten_percent_padding() -> None:
    frame = sample_frame(20)
    fig, ax = plt.subplots()
    try:
        _center_price_axis(ax, frame)
        low = float(frame["low"].min())
        high = float(frame["high"].max())
        span = high - low
        expected = (low - span * 0.10, high + span * 0.10)
        actual = ax.get_ylim()
        assert actual == expected
    finally:
        plt.close(fig)


def test_chart_fibs_are_filtered_to_visible_channel_area() -> None:
    frame = sample_frame(20)
    channel = {
        "quality": "valid",
        "x": list(range(len(frame))),
        "upper": [101.0] * len(frame),
        "mid": [100.0] * len(frame),
        "lower": [99.0] * len(frame),
    }
    fibs = {
        "retracements": [
            {"level_type": "retracement", "ratio": 0.38, "price": 100.2},
            {"level_type": "retracement", "ratio": 0.76, "price": 110.0},
        ],
        "extensions": [
            {"level_type": "extension", "ratio": 1.23, "price": 99.7},
            {"level_type": "extension", "ratio": 1.38, "price": 80.0},
        ],
    }
    fig, ax = plt.subplots()
    try:
        _center_price_axis(ax, frame)
        _draw_fibs(ax, fibs, frame, frame, channel)
        labels = {text.get_text().strip() for text in ax.texts}
        assert labels == {"38% Fib", "123% Ext"}
    finally:
        plt.close(fig)

def test_fibonacci_levels_are_anchored_to_confirmed_pivots() -> None:
    frame = sample_frame()
    pivots = detect_pivots(frame)
    levels = detect_horizontal_levels(frame, pivots)
    fibs = build_fibonacci_analysis(frame, pivots, levels)
    assert fibs.direction in {"up", "down", "uncertain"}
    if fibs.anchors:
        assert [round(level.ratio, 2) for level in fibs.retracements] == [0.0, 0.23, 0.38, 0.5, 0.62, 0.76, 1.0]
        assert [round(level.ratio, 2) for level in fibs.extensions] == [1.23, 1.38]


def test_lifecycle_exhaustion_and_decision_schema() -> None:
    frame = sample_frame()
    pivots = detect_pivots(frame)
    levels = detect_horizontal_levels(frame, pivots)
    channel = build_parallel_channel(frame, pivots)
    fibs = build_fibonacci_analysis(frame, pivots, levels)
    exhaustion = assess_exhaustion(frame, channel.__dict__, fibs)
    lifecycle = assess_lifecycle(frame, channel.__dict__, exhaustion.score)
    risk = calculate_risk("SPY", "etf", 100, 98, 104)
    model = adapter_for_chapter(1)
    result = model.predict(ModelRequest("SPY", "us_equity", 1, [{"close": 100.0}], {}, 3))
    panel = build_decision_panel(lifecycle, channel.__dict__, levels, fibs, exhaustion, risk, result)
    assert lifecycle.state in LIFECYCLE_STATES
    assert exhaustion.action_bias in PERMITTED_ACTIONS
    assert panel.permitted_action in PERMITTED_ACTIONS
    assert {"field", "value"}.issubset(decision_panel_rows(panel)[0])


def test_required_model_unavailable_schema() -> None:
    adapter = XGBoostLifecycleAdapter()
    request = ModelRequest("SPY", "us_equity", 21, [{"close": 100.0}], {"channel_score": 1, "exhaustion_score": 2, "volume_ratio": 1, "gap_percent": 0}, 4)
    result = adapter.predict(request)
    assert result.status == "model_unavailable"
    assert result.median_forecast == []
    assert set(result.lifecycle_probabilities) == set(LIFECYCLE_STATES)
    assert result.failure_reason


def test_chapter_presets_cover_all_25() -> None:
    assert len(CHAPTER_PRESETS) == 25
    assert get_chapter_preset(22).default_model_id == "chronos_bolt_es_forecast"


def test_replay_slice_does_not_include_future_rows() -> None:
    frame = sample_frame(80)
    replayed = replay_slice(frame, 39)
    assert len(replayed) == 40
    assert replayed.index[-1] == frame.index[39]


def test_forecast_is_tight_for_day_trading() -> None:
    forecast = build_baseline_forecast(sample_frame())
    width = float(forecast["high"].iloc[-1] - forecast["low"].iloc[-1])
    assert width / float(sample_frame()["close"].iloc[-1]) < 0.025


def test_report_generation() -> None:
    payload = {
        "symbol": "SPY",
        "asset_class": "etf",
        "market_profile": "us_equity",
        "chapter": 16,
        "chapter_title": "The Complete Adaptive Trading System",
        "generated_at": "2026-01-01T10:00:00",
        "data_source": "demo",
        "final_decision": "wait",
        "profile_rows": [{"profile": "Trend Map", "rows": 10}],
        "indicator_rows": [{"rsi": 55}],
        "decision_rows": [{"field": "permitted_action", "value": "wait"}],
        "setup_risk_rows": [{"risk_state": "normal"}],
        "module_rows": [{"model_status": "model_unavailable"}],
        "lifecycle_rows": [],
        "exhaustion_rows": [],
        "ledger_rows": [],
        "journal_rows": [],
        "structure_summary": "Lifecycle explained.",
        "setup_summary": "Decision explained.",
        "risk_summary": "Risk explained.",
        "forecast_summary": "Model status explained.",
        "generated_files": ["json/decision_summary.json"],
        "figure_paths": [],
    }
    report = build_markdown_report(payload)
    assert "## Decision" in report
    assert "**Data source** · demo" in report
    assert "paper-trading practice" in report
    for removed in ["## Summary", "## Indicators", "## Ledger", "## Journal", "## Files", "## Disclaimer"]:
        assert removed not in report


def test_docx_and_json_report_generation(tmp_path) -> None:
    target = write_json(tmp_path / "decision_summary.json", {"symbol": "SPY", "final_decision": "wait"})
    assert json.loads(target.read_text(encoding="utf-8"))["final_decision"] == "wait"
    payload = {
        "symbol": "SPY",
        "asset_class": "etf",
        "market_profile": "us_equity",
        "chapter": 16,
        "chapter_title": "The Complete Adaptive Trading System",
        "generated_at": "2026-01-01T10:00:00",
        "data_source": "demo",
        "final_decision": "wait",
        "profile_rows": [{"symbol": "SPY", "chapter": 16, "profile": "Trend Map", "interval": "30m", "lookback": "3d", "rows": 80, "last_close": 100, "status": "pass", "lifecycle": "compression", "channel": "valid"}],
        "indicator_rows": [{"symbol": "SPY", "profile": "Trend Map", "vwap": 100, "rsi": 55, "macd_status": "above signal", "volatility_status": "normal"}],
        "decision_rows": [{"field": "permitted_action", "value": "wait"}],
        "setup_risk_rows": [{"risk_state": "normal"}],
        "module_rows": [{"model_status": "model_unavailable"}],
        "ledger_rows": [],
        "journal_rows": [],
        "structure_summary": "Lifecycle explained.",
        "setup_summary": "Decision explained.",
        "risk_summary": "Risk explained.",
        "forecast_summary": "Model status explained.",
        "generated_files": ["json/decision_summary.json"],
        "figure_paths": [],
    }
    path = write_docx_report(tmp_path / "report.docx", payload)
    with ZipFile(path) as archive:
        document_xml = archive.read("word/document.xml").decode("utf-8")
    assert "Decision" in document_xml
    assert "Data source · demo" in document_xml
    assert "paper-trading practice" in document_xml
    for removed in ["Summary", "Indicators", "Ledger", "Journal", "Files", "Disclaimer"]:
        assert removed not in document_xml


def test_full_engine_generates_report(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    for key in ("DATA_CONNECTOR", "CUSTOM_MODEL_ADAPTERS", "SAMPLE_DATA_DIR", "DISPLAY", "WAYLAND_DISPLAY"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("MARKET_DATA_CACHE_DIR", "configured-cache")
    connector_factory = Mock(wraps=get_data_connector)
    monkeypatch.setattr("intraday_trend_navigator.analysis.data_loader.get_data_connector", connector_factory)
    network_connection = Mock(side_effect=AssertionError("Offline analysis attempted a network connection"))
    monkeypatch.setattr("socket.socket.connect", network_connection)
    monkeypatch.setattr("socket.getaddrinfo", network_connection)
    result = run_full_analysis("SPY", chapter=21, output_root="outputs")
    network_connection.assert_not_called()
    assert connector_factory.call_count == 3
    assert all(call.args[0].market_data_cache_dir == "configured-cache" for call in connector_factory.call_args_list)
    assert plt.get_backend().lower() == "agg"
    assert result.final_decision in PERMITTED_ACTIONS
    assert result.decision_summary["model_result"]["status"] == "model_unavailable"
    assert result.data_source == "SYNTHETIC_SAMPLE educational OHLCV"
    assert len(result.profile_rows) == 3
    figures = list((Path(result.output_dir) / "figures").glob("*.png"))
    assert len(figures) == 4
    for figure in figures:
        assert figure.read_bytes().startswith(b"\x89PNG")
    assert any(item.endswith("reports/SPY_analysis_report.docx") for item in result.generated_files)
    assert any(item.endswith("tables/journal_rows.csv") for item in result.generated_files)








