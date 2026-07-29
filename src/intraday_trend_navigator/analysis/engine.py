from __future__ import annotations

from dataclasses import asdict, is_dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from intraday_trend_navigator.analysis.data_loader import load_market_data
from intraday_trend_navigator.analysis.exhaustion import assess_exhaustion
from intraday_trend_navigator.analysis.fibonacci import build_fib_trade_plan, build_fibonacci_analysis
from intraday_trend_navigator.analysis.forecasting import build_baseline_forecast
from intraday_trend_navigator.analysis.fusion import build_decision_panel, decision_panel_rows
from intraday_trend_navigator.analysis.indicators import add_indicators, indicator_alignment
from intraday_trend_navigator.analysis.lifecycle import assess_lifecycle, build_session_ledger
from intraday_trend_navigator.analysis.model_adapters import adapter_for_chapter, load_custom_adapter
from intraday_trend_navigator.analysis.models import AnalysisResult, ModelRequest, ModelResult
from intraday_trend_navigator.analysis.risk_engine import calculate_risk
from intraday_trend_navigator.analysis.structure import build_parallel_channel, classify_structure, detect_horizontal_levels, detect_pivots, validate_data
from intraday_trend_navigator.charts.charting import plot_candlestick, plot_forecast_overlay
from intraday_trend_navigator.config.chapter_presets import get_chapter_preset
from intraday_trend_navigator.config.profiles import TIMEFRAME_PROFILES
from intraday_trend_navigator.config.settings import load_settings
from intraday_trend_navigator.config.symbols import infer_asset_class, infer_market_profile, normalize_symbol
from intraday_trend_navigator.journal.store import paper_trade_from_decision, paper_trade_rows
from intraday_trend_navigator.reports.report_writer import build_markdown_report, write_csv, write_docx_report, write_json, write_markdown
from intraday_trend_navigator.utils.files import make_run_folder, relative_files, safe_symbol_token


def _round(value: Any, digits: int = 4) -> Any:
    if value is None:
        return ""
    try:
        return round(float(value), digits)
    except Exception:
        return value


def _plain(value: Any) -> Any:
    if is_dataclass(value):
        return asdict(value)
    if isinstance(value, list):
        return [_plain(item) for item in value]
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    return value


def _indicator_row(symbol: str, profile_name: str, frame: pd.DataFrame) -> dict[str, Any]:
    latest = frame.iloc[-1]
    rsi_value = _round(latest.get("rsi14", ""))
    return {
        "symbol": symbol,
        "profile": profile_name,
        "vwap": _round(latest.get("vwap", "")),
        "rsi": rsi_value,
        "rsi_status": "high" if rsi_value != "" and rsi_value > 65 else "low" if rsi_value != "" and rsi_value < 35 else "balanced",
        "macd_status": "above signal" if latest.get("macd", 0) > latest.get("macd_signal", 0) else "below or mixed",
        "atr": _round(latest.get("atr14", "")),
        "volatility_status": "elevated" if latest.get("atr14", 0) / max(latest.get("close", 1), 1e-9) > 0.025 else "normal",
    }


def _risk_prices(active_frame: pd.DataFrame, channel: dict[str, object], levels: list[Any]) -> tuple[float, float, float]:
    latest = active_frame.iloc[-1]
    entry = float(latest["close"])
    atr = float(latest.get("atr14", 0)) or max(entry * 0.006, 0.01)
    direction = str(channel.get("direction", "flat"))
    supports = [float(level.price) for level in levels if level.kind == "support"]
    resistances = [float(level.price) for level in levels if level.kind == "resistance"]
    lower = channel.get("lower") or []
    upper = channel.get("upper") or []
    if direction == "down":
        stop = min([p for p in resistances if p >= entry] or [float(upper[-1]) if upper else entry + 1.2 * atr])
        target = max([p for p in supports if p <= entry] or [entry - 2.2 * atr])
    else:
        stop = max([p for p in supports if p <= entry] or [float(lower[-1]) if lower else entry - 1.2 * atr])
        target = min([p for p in resistances if p >= entry] or [entry + 2.2 * atr])
    if abs(entry - stop) < atr * 0.25:
        stop = entry - 1.1 * atr if direction != "down" else entry + 1.1 * atr
    if abs(target - entry) < abs(entry - stop):
        target = entry + 2.0 * abs(entry - stop) if direction != "down" else entry - 2.0 * abs(entry - stop)
    return entry, stop, target


def _bars_for_model(frame: pd.DataFrame, limit: int = 180) -> list[dict[str, Any]]:
    bars: list[dict[str, Any]] = []
    for timestamp, row in frame.tail(limit).iterrows():
        bars.append(
            {
                "timestamp": timestamp.isoformat() if hasattr(timestamp, "isoformat") else str(timestamp),
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "close": float(row["close"]),
                "volume": float(row.get("volume", 0) or 0),
            }
        )
    return bars


def _feature_bundle(active_frame: pd.DataFrame, channel: dict[str, object], exhaustion_score: float) -> dict[str, Any]:
    latest = active_frame.iloc[-1]
    volume_ratio = 0.0
    if "volume" in active_frame and "volume_avg20" in active_frame:
        denominator = float(latest.get("volume_avg20", 0) or 0)
        volume_ratio = float(latest.get("volume", 0) or 0) / denominator if denominator else 0.0
    close_window = [float(value) for value in active_frame["close"].tail(96).tolist()]
    return {
        "channel_score": float(channel.get("score", 0) or 0),
        "exhaustion_score": float(exhaustion_score),
        "volume_ratio": round(volume_ratio, 4),
        "gap_percent": 0.0,
        "close_window": close_window,
        "overnight_range": 0.0,
        "cash_session_position": "regular_session",
        "volatility_regime": "elevated" if float(latest.get("atr14", 0) or 0) / max(float(latest.get("close", 1)), 1e-9) > 0.025 else "normal",
        "event_window": "not_configured",
        "session_label": "regular" if active_frame.attrs.get("is_synthetic", False) else "provider_session",
        "rate_context": "not_configured",
        "operating_window": "24x7" if str(active_frame.attrs.get("symbol", "")).endswith("-USD") else "intraday",
    }


def _model_adapter(chapter: int, market_profile: str):
    settings = load_settings()
    if settings.custom_model_adapters.strip():
        for dotted_path in [part.strip() for part in settings.custom_model_adapters.split(",") if part.strip()]:
            adapter = load_custom_adapter(dotted_path)
            if market_profile in getattr(adapter, "supported_markets", set()):
                return adapter
    return adapter_for_chapter(chapter)


def _model_result_to_forecast(frame: pd.DataFrame, model_result: ModelResult, fallback: pd.DataFrame) -> pd.DataFrame:
    if model_result.status == "ok" and model_result.median_forecast:
        forecast = pd.DataFrame({"median": model_result.median_forecast})
        low = model_result.quantiles.get("q10") or model_result.quantiles.get("low")
        high = model_result.quantiles.get("q90") or model_result.quantiles.get("high")
        if low and high:
            forecast["low"] = low
            forecast["high"] = high
        else:
            last = float(frame["close"].iloc[-1])
            band = abs(last) * 0.0015
            forecast["low"] = forecast["median"] - band
            forecast["high"] = forecast["median"] + band
        direction = "up" if float(forecast["median"].iloc[-1]) > float(frame["close"].iloc[-1]) else "down" if float(forecast["median"].iloc[-1]) < float(frame["close"].iloc[-1]) else "sideways"
        forecast["direction"] = direction
        forecast["source"] = model_result.model_id
        return forecast
    fallback = fallback.copy()
    fallback["source"] = "deterministic_baseline"
    return fallback


def run_full_analysis(symbol: str, chapter: int = 16, output_root: str | Path = "outputs", cache_dir: str | Path = "data/market_cache") -> AnalysisResult:
    display_symbol = normalize_symbol(symbol)
    if not display_symbol:
        raise ValueError("Please choose or type a symbol.")
    chapter_preset = get_chapter_preset(chapter)
    asset_class = infer_asset_class(display_symbol)
    market_profile = infer_market_profile(display_symbol)
    safe_symbol = safe_symbol_token(display_symbol)
    run_folder = make_run_folder(output_root, display_symbol)
    generated_at = datetime.now().isoformat(timespec="seconds")
    warnings: list[str] = []

    frames: dict[str, pd.DataFrame] = {}
    quality_rows: list[dict[str, Any]] = []
    indicator_rows: list[dict[str, Any]] = []
    structures: dict[str, Any] = {}
    pivots_by_profile: dict[str, list[Any]] = {}
    levels_by_profile: dict[str, list[Any]] = {}
    fibs_by_profile: dict[str, Any] = {}
    channels: dict[str, dict[str, Any]] = {}
    lifecycle_by_profile: dict[str, Any] = {}
    exhaustion_by_profile: dict[str, Any] = {}
    forecasts_by_profile: dict[str, pd.DataFrame] = {}
    figure_paths: list[str] = []

    for profile_key, profile in TIMEFRAME_PROFILES.items():
        frame = add_indicators(load_market_data(display_symbol, profile_key, cache_dir=cache_dir))
        frames[profile_key] = frame
        quality = validate_data(display_symbol, profile.label, frame)
        structure = classify_structure(display_symbol, profile.label, frame)
        pivots = detect_pivots(frame)
        levels = detect_horizontal_levels(frame, pivots)
        channel = asdict(build_parallel_channel(frame, pivots))
        fibs = build_fibonacci_analysis(frame, pivots, levels)
        exhaustion = assess_exhaustion(frame, channel, fibs)
        lifecycle = assess_lifecycle(frame, channel, exhaustion.score)
        forecast = build_baseline_forecast(frame, steps=12)

        structures[profile_key] = structure
        pivots_by_profile[profile_key] = pivots
        levels_by_profile[profile_key] = levels
        channels[profile_key] = channel
        fibs_by_profile[profile_key] = fibs
        lifecycle_by_profile[profile_key] = lifecycle
        exhaustion_by_profile[profile_key] = exhaustion
        forecasts_by_profile[profile_key] = forecast

        if quality.status != "pass":
            warnings.extend(quality.notes)
        if channel.get("quality") == "rejected":
            warnings.append(f"{profile.label}: trend channel rejected - {channel.get('rejection_reason')}")
        warnings.extend(f"{profile.label}: {note}" for note in fibs.warnings)

        quality_rows.append(
            {
                "symbol": display_symbol,
                "chapter": chapter_preset.chapter,
                "profile": profile.label,
                "interval": profile.interval,
                "lookback": profile.period,
                "rows": quality.row_count,
                "last_timestamp": quality.last_timestamp,
                "last_close": quality.last_close,
                "data_source": quality.source,
                "status": quality.status,
                "structure": structure.classification,
                "lifecycle": lifecycle.state,
                "channel": channel.get("quality", ""),
            }
        )
        indicator_rows.append(_indicator_row(display_symbol, profile.label, frame))
        write_csv(run_folder / "data" / f"{safe_symbol}_ohlcv_{profile.key}_{profile.interval}_{profile.period}.csv", frame)

    active_frame = frames["active_setup"]
    active_channel = channels["active_setup"]
    active_levels = levels_by_profile["active_setup"]
    execution_frame = frames["trade_execution"]
    execution_direction = str(channels["trade_execution"].get("direction", "flat"))
    if execution_direction not in {"up", "down"}:
        execution_direction = str(active_channel.get("direction", "flat"))
    trade_plan = build_fib_trade_plan(execution_frame, fibs_by_profile["trade_execution"], execution_direction)
    if trade_plan:
        entry = float(trade_plan["entry"])
        stop = float(trade_plan["stop"])
        target = float(trade_plan["target"])
    else:
        entry, stop, target = _risk_prices(active_frame, active_channel, active_levels)
    risk = calculate_risk(display_symbol, asset_class, entry, stop, target)

    features = _feature_bundle(active_frame, active_channel, exhaustion_by_profile["active_setup"].score)
    request = ModelRequest(display_symbol, market_profile, int(chapter_preset.chapter), _bars_for_model(active_frame), features, forecast_horizon=12)
    adapter = _model_adapter(chapter_preset.chapter, market_profile)
    adapter.load()
    model_result = adapter.predict(request)
    model_forecast = _model_result_to_forecast(active_frame, model_result, forecasts_by_profile["active_setup"])
    for key in forecasts_by_profile:
        if key == "active_setup":
            forecasts_by_profile[key] = model_forecast

    decision_panel = build_decision_panel(
        lifecycle_by_profile["active_setup"],
        active_channel,
        active_levels,
        fibs_by_profile["active_setup"],
        exhaustion_by_profile["active_setup"],
        risk,
        model_result,
    )
    paper_trade = paper_trade_from_decision(display_symbol, market_profile, decision_panel, risk, model_result, "Educational paper-journal row generated from current decision panel.")
    setup_alignment, alignment_notes = indicator_alignment(active_frame)

    profile_figure_names = {
        "trend_map": "figure_1_trend_map.png",
        "active_setup": "figure_2_active_setup.png",
        "trade_execution": "figure_3_execution.png",
    }
    for profile_key, profile in TIMEFRAME_PROFILES.items():
        frame = frames[profile_key]
        watermark = "SYNTHETIC SAMPLE" if frame.attrs.get("is_synthetic", False) or str(frame.attrs.get("source", "")).startswith("SYNTHETIC") else ""
        figure_paths.append(
            str(
                plot_candlestick(
                    frame,
                    run_folder / "figures" / profile_figure_names[profile_key],
                    profile.label,
                    zones=levels_by_profile[profile_key],
                    channel=channels[profile_key],
                    fibs=fibs_by_profile[profile_key],
                    decision_panel=decision_panel if profile_key != "trend_map" else None,
                    forecast=forecasts_by_profile[profile_key],
                    watermark=watermark,
                    trade_plan=trade_plan if profile_key == "trade_execution" else None,
                )
            )
        )
    figure_paths.append(str(plot_forecast_overlay(active_frame, model_forecast, run_folder / "figures" / "figure_4_forecast.png", "Forecast", channel=active_channel, watermark="SYNTHETIC SAMPLE" if active_frame.attrs.get("is_synthetic", False) else "")))

    decision_rows = decision_panel_rows(decision_panel)
    setup_risk_rows = [
        {
            "symbol": display_symbol,
            "chapter": chapter_preset.chapter,
            "setup_alignment": setup_alignment,
            "lifecycle_state": decision_panel.lifecycle_state,
            "permitted_action": decision_panel.permitted_action,
            "entry_or_wait_zone": decision_panel.entry_or_wait_zone,
            "invalidation": decision_panel.structural_invalidation,
            "planned_entry": risk.example_entry,
            "planned_stop": risk.example_stop,
            "planned_target": risk.example_target,
            "fib_trade_basis": trade_plan.get("basis", "fallback structural risk plan"),
            "first_target": decision_panel.first_target,
            "primary_target": decision_panel.primary_target,
            "risk_state": risk.risk_state,
            "risk_status": risk.final_risk_status,
            "exhaustion_score": decision_panel.exhaustion_score,
        }
    ]
    module_rows = [
        {
            "symbol": display_symbol,
            "chapter": chapter_preset.chapter,
            "market_profile": market_profile,
            "model_id": model_result.model_id,
            "model_version": model_result.model_version,
            "model_status": model_result.status,
            "failure_reason": model_result.failure_reason,
            "forecast_source": str(model_forecast.get("source", pd.Series([""])).iloc[-1]) if "source" in model_forecast else "",
            "forecast_direction": str(model_forecast["direction"].iloc[-1]) if "direction" in model_forecast else "sideways",
            "median_end": _round(float(model_forecast["median"].iloc[-1])) if not model_forecast.empty else "",
            "uncertainty": model_result.uncertainty,
        }
    ]
    lifecycle_rows = [{"profile": TIMEFRAME_PROFILES[key].label, **asdict(value)} for key, value in lifecycle_by_profile.items()]
    exhaustion_rows = [{"profile": TIMEFRAME_PROFILES[key].label, **asdict(value)} for key, value in exhaustion_by_profile.items()]
    level_rows = [{"profile": TIMEFRAME_PROFILES[key].label, **asdict(level)} for key, levels in levels_by_profile.items() for level in levels]
    fib_rows = []
    for key, fibs in fibs_by_profile.items():
        for anchor in fibs.anchors:
            fib_rows.append({"profile": TIMEFRAME_PROFILES[key].label, "kind": "anchor", **asdict(anchor)})
        for level in fibs.retracements + fibs.extensions:
            fib_rows.append({"profile": TIMEFRAME_PROFILES[key].label, **asdict(level)})
    ledger = build_session_ledger(active_frame, active_channel)
    ledger_rows = [asdict(episode) for episode in ledger.episodes]
    journal_rows = paper_trade_rows(paper_trade)

    write_csv(run_folder / "tables" / "timeframe_profile_summary.csv", quality_rows)
    write_csv(run_folder / "tables" / "indicator_summary.csv", indicator_rows)
    write_csv(run_folder / "tables" / "decision_panel.csv", decision_rows)
    write_csv(run_folder / "tables" / "setup_risk_decision.csv", setup_risk_rows)
    write_csv(run_folder / "tables" / "model_output.csv", module_rows)
    write_csv(run_folder / "tables" / "lifecycle_summary.csv", lifecycle_rows)
    write_csv(run_folder / "tables" / "exhaustion_summary.csv", exhaustion_rows)
    write_csv(run_folder / "tables" / "support_resistance_levels.csv", level_rows)
    write_csv(run_folder / "tables" / "fibonacci_levels.csv", fib_rows)
    write_csv(run_folder / "tables" / "trend_ledger.csv", ledger_rows)
    write_csv(run_folder / "tables" / "journal_rows.csv", journal_rows)
    write_csv(run_folder / "data" / "forecast_output.csv", model_forecast)

    source_set = sorted({str(row["data_source"]) for row in quality_rows})
    decision_summary = {
        "symbol": display_symbol,
        "safe_symbol": safe_symbol,
        "chapter": asdict(chapter_preset),
        "asset_class": asset_class,
        "market_profile": market_profile,
        "generated_at": generated_at,
        "data_source": " / ".join(source_set),
        "data_quality_status": "pass" if all(row["status"] == "pass" for row in quality_rows) else "warning",
        "final_decision": decision_panel.permitted_action,
        "decision_panel": _plain(decision_panel),
        "model_result": _plain(model_result),
        "risk_result": asdict(risk),
        "fib_trade_plan": trade_plan,
        "structure_notes": {key: value.notes for key, value in structures.items()},
        "indicator_notes": alignment_notes,
        "warnings": warnings,
        "paper_trading_only": True,
        "live_broker_execution": False,
        "market_internals": "not provided or inferred by this public app",
    }
    write_json(run_folder / "json" / "decision_summary.json", decision_summary)
    write_json(run_folder / "json" / "model_result.json", model_result)
    write_json(run_folder / "json" / "paper_journal_entry.json", paper_trade)

    report_payload = {
        "symbol": display_symbol,
        "asset_class": asset_class,
        "market_profile": market_profile,
        "chapter": chapter_preset.chapter,
        "chapter_title": chapter_preset.title,
        "generated_at": generated_at,
        "data_source": decision_summary["data_source"],
        "final_decision": decision_panel.permitted_action,
        "profile_rows": quality_rows,
        "indicator_rows": indicator_rows,
        "decision_rows": decision_rows,
        "setup_risk_rows": setup_risk_rows,
        "module_rows": module_rows,
        "lifecycle_rows": lifecycle_rows,
        "exhaustion_rows": exhaustion_rows,
        "level_rows": level_rows[:20],
        "fib_rows": fib_rows[:40],
        "ledger_rows": ledger_rows,
        "journal_rows": journal_rows,
        "structure_summary": f"Active setup lifecycle is {decision_panel.lifecycle_state}; channel quality is {decision_panel.channel_quality}; trend number is {decision_panel.trend_number}.",
        "setup_summary": f"Action {decision_panel.permitted_action}; zone {decision_panel.entry_or_wait_zone}; invalidation {decision_panel.structural_invalidation}; targets {decision_panel.first_target} and {decision_panel.primary_target}.",
        "risk_summary": f"Risk state {risk.risk_state}; status {risk.final_risk_status}; reward/risk {risk.reward_risk}; reason {risk.reason_code}.",
        "forecast_summary": f"Model {model_result.model_id} status {model_result.status}. Forecast path source: {module_rows[0]['forecast_source']}. Required models return model_unavailable rather than fabricated output when missing.",
        "generated_files": [],
        "figure_paths": figure_paths,
    }
    generated_files = relative_files(run_folder)
    report_payload["generated_files"] = generated_files
    report = build_markdown_report(report_payload)
    report_path = write_markdown(run_folder / "reports" / f"{safe_symbol}_analysis_report.md", report)
    docx_report_path = write_docx_report(run_folder / "reports" / f"{safe_symbol}_analysis_report.docx", report_payload)
    generated_files = relative_files(run_folder)
    decision_summary["generated_files"] = generated_files
    write_json(run_folder / "json" / "decision_summary.json", decision_summary)
    write_json(run_folder / "logs" / "run_log.json", {"warnings": warnings, "generated_files": generated_files, "chapter": chapter_preset.chapter})

    return AnalysisResult(
        symbol=display_symbol,
        safe_symbol=safe_symbol,
        asset_class=asset_class,
        output_dir=str(run_folder),
        generated_at=generated_at,
        data_source=decision_summary["data_source"],
        final_decision=decision_panel.permitted_action,
        profile_rows=quality_rows,
        indicator_rows=indicator_rows,
        setup_risk_rows=setup_risk_rows,
        module_rows=module_rows,
        decision_summary=decision_summary,
        generated_files=generated_files,
        report_path=str(report_path),
        docx_report_path=str(docx_report_path),
        warnings=warnings,
    )


