from __future__ import annotations

from dataclasses import asdict

from intraday_trend_navigator.analysis.models import DecisionPanel, EvidenceItem, ExhaustionAssessment, FibonacciAnalysis, LifecycleAssessment, ModelResult, RiskResult


def build_decision_panel(
    lifecycle: LifecycleAssessment,
    channel: dict[str, object],
    levels,
    fibs: FibonacciAnalysis,
    exhaustion: ExhaustionAssessment,
    risk: RiskResult,
    model_result: ModelResult,
) -> DecisionPanel:
    close_mid = _last(channel.get("mid"))
    supports = [float(level.price if hasattr(level, "price") else level.get("price")) for level in levels if (getattr(level, "kind", None) or level.get("kind")) == "support"] if levels else []
    resistances = [float(level.price if hasattr(level, "price") else level.get("price")) for level in levels if (getattr(level, "kind", None) or level.get("kind")) == "resistance"] if levels else []
    nearest_support = max(supports) if supports else _last(channel.get("lower"))
    nearest_resistance = min(resistances) if resistances else _last(channel.get("upper"))
    direction = lifecycle.direction
    if risk.risk_state in {"shutdown", "recovery"}:
        action = "avoid"
    elif lifecycle.state in {"compression", "new_balance"}:
        action = "wait"
    elif exhaustion.score >= 75:
        action = "exit"
    elif exhaustion.score >= 58:
        action = "reduce"
    elif lifecycle.state == "confirmed_reversal":
        action = "reverse"
    elif lifecycle.state in {"initial_expansion", "established_trend"} and risk.final_risk_status in {"approved", "manual review"}:
        action = "enter" if risk.final_risk_status == "approved" else "wait"
    elif lifecycle.state == "extended_trend":
        action = "hold"
    else:
        action = "wait"
    invalidation = nearest_support if direction == "up" else nearest_resistance if direction == "down" else close_mid
    first_target = close_mid
    primary = nearest_resistance if direction == "up" else nearest_support if direction == "down" else None
    fib_context = _fib_context(fibs)
    remaining = abs(primary - close_mid) if primary is not None and close_mid is not None else None
    evidence_for = list(lifecycle.evidence) + list(exhaustion.evidence[:3]) + [EvidenceItem("model", model_result.status, model_result.directional_confidence, model_result.failure_reason or model_result.model_id)]
    invalidation_evidence = [EvidenceItem("invalidation", str(invalidation), 1.0, "Current hold thesis fails at this structural reference.")]
    return DecisionPanel(
        current_direction=direction,
        lifecycle_state=lifecycle.state,
        trend_number=lifecycle.trend_number,
        trend_age=lifecycle.trend_age_bars,
        phase_confidence=lifecycle.confidence,
        channel_quality=str(channel.get("quality", "weak")),
        nearest_support=nearest_support,
        channel_midpoint=close_mid,
        nearest_resistance=nearest_resistance,
        entry_or_wait_zone=_entry_zone(direction, nearest_support, nearest_resistance, close_mid),
        structural_invalidation=invalidation,
        first_target=first_target,
        primary_target=primary,
        fibonacci_context=fib_context,
        remaining_opportunity=round(remaining, 6) if remaining is not None else None,
        exhaustion_score=exhaustion.score,
        transition_trigger="Channel break plus failed retest and participation deterioration.",
        reversal_confirmation_trigger="Opposite swing sequence, failed retest, and renewed participation.",
        profit_protection_action=exhaustion.action_bias,
        permitted_action=action,
        risk_state_permission=f"{risk.risk_state}: {risk.reason_code}",
        evidence_for=evidence_for,
        invalidation_evidence=invalidation_evidence,
    )


def decision_panel_rows(panel: DecisionPanel) -> list[dict[str, object]]:
    payload = asdict(panel)
    return [{"field": key, "value": value} for key, value in payload.items() if key not in {"evidence_for", "invalidation_evidence"}]


def _last(values) -> float | None:
    if not values:
        return None
    try:
        return round(float(values[-1]), 6)
    except Exception:
        return None


def _fib_context(fibs: FibonacciAnalysis) -> str:
    confluence = [level.label for level in fibs.retracements + fibs.extensions if level.confluence]
    reached = fibs.extensions[-1].label if fibs.extensions else "none"
    return f"direction={fibs.direction}; confluence={', '.join(confluence) if confluence else 'none'}; outer_reference={reached}"


def _entry_zone(direction: str, support: float | None, resistance: float | None, midpoint: float | None) -> str:
    if direction == "up" and support is not None and midpoint is not None:
        return f"Pullback zone between {support:.4f} and {midpoint:.4f}"
    if direction == "down" and resistance is not None and midpoint is not None:
        return f"Failed rally zone between {midpoint:.4f} and {resistance:.4f}"
    return "Wait for edge or confirmed acceptance outside balance."