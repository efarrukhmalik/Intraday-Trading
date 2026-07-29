from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
import json

from intraday_trend_navigator.analysis.models import PaperTrade
from intraday_trend_navigator.utils.files import ensure_dir


def paper_trade_from_decision(symbol: str, market: str, panel, risk, model_result, notes: str = "") -> PaperTrade:
    return PaperTrade(
        symbol=symbol,
        market=market,
        trend_number=panel.trend_number,
        lifecycle_state=panel.lifecycle_state,
        direction=panel.current_direction,
        entry_reason="; ".join(item.label for item in panel.evidence_for[:4]),
        entry_zone=panel.entry_or_wait_zone,
        structural_invalidation=panel.structural_invalidation,
        first_target=panel.first_target,
        primary_target=panel.primary_target,
        position_size=risk.position_size,
        max_planned_loss=risk.risk_dollars,
        risk_state=risk.risk_state,
        model_id=model_result.model_id,
        notes=notes,
    )


def paper_trade_rows(trade: PaperTrade) -> list[dict[str, object]]:
    return [asdict(trade)]


def append_jsonl(path: str | Path, row: dict[str, object]) -> Path:
    target = Path(path)
    ensure_dir(target.parent)
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, default=str) + "\n")
    return target
