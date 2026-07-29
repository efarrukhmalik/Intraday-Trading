from __future__ import annotations

from intraday_trend_navigator.analysis.models import RiskResult


def calculate_risk(
    symbol: str,
    asset_class: str,
    entry: float,
    stop: float,
    target: float,
    account_size: float = 100_000.0,
    risk_percent: float = 1.0,
    max_daily_loss_percent: float = 3.0,
    weekly_loss_percent: float = 0.0,
    consecutive_losses: int = 0,
    spread_percent: float = 0.0,
) -> RiskResult:
    notes: list[str] = []
    risk_dollars = max(account_size * (risk_percent / 100), 0.0)
    risk_per_unit = abs(entry - stop)
    if account_size <= 0 or risk_percent <= 0:
        return RiskResult(symbol=symbol, asset_class=asset_class, example_account_size=account_size, example_risk_percent=risk_percent, example_entry=entry, example_stop=stop, example_target=target, risk_dollars=0, risk_per_unit=0, position_size=0, reward_risk=None, final_risk_status="blocked by risk", risk_state="shutdown", reason_code="invalid_account_risk", notes=["Account size and risk percent must be positive."])
    if risk_per_unit <= 0:
        return RiskResult(symbol=symbol, asset_class=asset_class, example_account_size=account_size, example_risk_percent=risk_percent, example_entry=entry, example_stop=stop, example_target=target, risk_dollars=round(risk_dollars, 2), risk_per_unit=0, position_size=0, reward_risk=None, final_risk_status="invalid stop", risk_state="shutdown", reason_code="invalid_stop", notes=["Entry and stop cannot be the same price."])

    size = risk_dollars / risk_per_unit
    if asset_class in {"stock", "etf"}:
        size = int(size)
    elif asset_class == "forex":
        size = round(size, 2)
    elif asset_class == "crypto":
        size = round(size, 6)
    reward = abs(target - entry)
    reward_risk = round(reward / risk_per_unit, 2)

    risk_state = "normal"
    status = "approved"
    reason_code = "risk_ok"
    if consecutive_losses >= 5 or weekly_loss_percent >= 8:
        risk_state, status, reason_code = "shutdown", "blocked by risk", "loss_limit_shutdown"
        notes.append("Weekly loss or consecutive-loss threshold requires shutdown state.")
    elif consecutive_losses >= 3 or weekly_loss_percent >= 5:
        risk_state, status, reason_code = "recovery", "blocked by risk", "recovery_mode"
        notes.append("Recovery mode blocks new risk until process review is complete.")
    elif spread_percent > 0.25:
        risk_state, status, reason_code = "restricted", "reduce size", "liquidity_spread_veto"
        size *= 0.25
        notes.append("Spread/slippage estimate requires restricted-size mode.")
    elif risk_percent > 2 or risk_dollars / account_size * 100 > max_daily_loss_percent:
        risk_state, status, reason_code = "restricted", "reduce size", "daily_risk_limit"
        size *= 0.5
        notes.append("Risk exceeds conservative daily planning limits; reduced-size mode applies.")
    elif reward_risk < 1.5:
        risk_state, status, reason_code = "caution", "manual review", "low_reward_risk"
        notes.append("Reward/risk is below the preferred planning threshold.")

    return RiskResult(
        symbol=symbol,
        asset_class=asset_class,
        example_account_size=account_size,
        example_risk_percent=risk_percent,
        example_entry=round(entry, 6),
        example_stop=round(stop, 6),
        example_target=round(target, 6),
        risk_dollars=round(risk_dollars, 2),
        risk_per_unit=round(risk_per_unit, 6),
        position_size=round(size, 6),
        reward_risk=reward_risk,
        final_risk_status=status,
        risk_state=risk_state,
        reason_code=reason_code,
        notes=notes or ["Risk calculation completed. Models cannot override this risk state."],
    )