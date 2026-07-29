from __future__ import annotations

from intraday_trend_navigator.analysis.models import ChapterPreset

COMMON_OBJECTS = [
    "primary_trendline",
    "parallel_boundary",
    "channel_midpoint",
    "horizontal_support_resistance",
    "swing_highs_lows",
    "vwap",
    "fibonacci_retracements",
    "fibonacci_extensions",
    "entry_wait_zone",
    "invalidation",
    "targets",
    "trend_number",
]

COMMON_PANEL_FIELDS = [
    "current_direction",
    "lifecycle_state",
    "trend_number",
    "trend_age",
    "phase_confidence",
    "channel_quality",
    "nearest_support",
    "channel_midpoint",
    "nearest_resistance",
    "entry_or_wait_zone",
    "structural_invalidation",
    "first_target",
    "primary_target",
    "fibonacci_context",
    "remaining_opportunity",
    "exhaustion_score",
    "transition_trigger",
    "reversal_confirmation_trigger",
    "profit_protection_action",
    "permitted_action",
    "risk_state_permission",
]

CHAPTER_PRESETS: list[ChapterPreset] = [
    ChapterPreset(1, "Markets Change Before Traders Do", "show lifecycle change before decision", "See compression, expansion, and transition before reacting.", "generic", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "baseline educational scenario"),
    ChapterPreset(2, "The Two-to-Four Trend Trading Day", "number each intraday trend", "Separate first, second, third, and fourth trend attempts.", "generic", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "baseline educational scenario"),
    ChapterPreset(3, "The Bull Trend Lifecycle", "bull channel with fib pullbacks", "Track initial expansion through late-trend exhaustion.", "us_equity", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "baseline educational scenario"),
    ChapterPreset(4, "The Bear Trend Lifecycle", "bear channel with failed rallies", "Track downside continuation and reversal risk.", "us_equity", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "baseline educational scenario"),
    ChapterPreset(5, "Exhaustion, Reversal, and the Giveback Trap", "profit-protection transition map", "Protect open profit when trend quality deteriorates.", "generic", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "baseline educational scenario"),
    ChapterPreset(6, "Low-Volatility Compression", "tight balance and breakout map", "Wait until compressed structure resolves.", "generic", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "baseline educational scenario"),
    ChapterPreset(7, "High-Volatility Expansion", "wide range expansion control", "Avoid chasing expansion without structure.", "generic", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "baseline educational scenario"),
    ChapterPreset(8, "Risk-On and Risk-Off Conditions", "market regime permission", "Let risk state govern whether signals are tradable.", "us_equity", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "baseline educational scenario"),
    ChapterPreset(9, "Rate- and Inflation-Sensitive Sessions", "macro-sensitive continuation", "Respect rate and inflation context around intraday trends.", "us_equity", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "baseline educational scenario"),
    ChapterPreset(10, "Liquidity Shocks, Correlation Breakdowns, and Crisis Transitions", "shock transition and avoid state", "Identify when conditions are too unstable to trade normally.", "generic", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "baseline educational scenario"),
    ChapterPreset(11, "Pre-Market, Post-Market, and Incomplete Price Discovery", "regular versus extended context", "Distinguish incomplete discovery from cash-session acceptance.", "us_equity", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "baseline educational scenario"),
    ChapterPreset(12, "Gap Formation and Gap Trades", "gap reference map", "Plan around gap fill, hold, and continuation references.", "us_equity", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "baseline educational scenario"),
    ChapterPreset(13, "Breakout and Breakdown Trades", "acceptance outside balance", "Require structure and follow-through after range escape.", "generic", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "baseline educational scenario"),
    ChapterPreset(14, "Failed Breakouts, Failed Breakdowns, and Trend Reversals", "failure and reversal confirmation", "Separate failed continuation from true reversal.", "generic", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "baseline educational scenario"),
    ChapterPreset(15, "Trading Earnings, Economic Data, News, and Market Reactions", "event reaction risk", "Use event windows as risk context, not predictions.", "us_equity", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "baseline educational scenario"),
    ChapterPreset(16, "The Complete Adaptive Trading System", "full decision stack", "Combine channel, lifecycle, fibs, risk, and model status.", "generic", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "baseline educational scenario"),
    ChapterPreset(17, "Managing Open Profit Through Trend Transitions", "hold reduce exit map", "Translate exhaustion into position management actions.", "generic", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "baseline educational scenario"),
    ChapterPreset(18, "Daily and Weekly Loss Limits and Losing-Streak Protocols", "risk-state controls", "Make shutdown and recovery states explicit.", "generic", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "baseline educational scenario"),
    ChapterPreset(19, "Behavioral Risk and Recovery After Drawdown", "recovery permissions", "Use restricted permissions after drawdown instead of revenge trading.", "generic", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "baseline educational scenario"),
    ChapterPreset(20, "Simple Calls and Puts for High-Volatility Intraday Trends", "option-ready trend map", "Use underlying trend structure before considering option selection.", "us_equity", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "baseline educational scenario"),
    ChapterPreset(21, "One Stock: The Complete Intraday Trend Cycle", "stock lifecycle classifier diagnostics", "Expose XGBoost lifecycle and exhaustion model health.", "us_equity", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "xgboost lifecycle/exhaustion classifier", "xgboost_lifecycle_exhaustion"),
    ChapterPreset(22, "E-mini S&P 500 Futures: Reading the Whole Auction", "ES auction forecast", "Expose Chronos-Bolt forecast availability for ES.", "es_futures", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "Chronos-Bolt forecast", "chronos_bolt_es_forecast"),
    ChapterPreset(23, "Crude Oil Futures: Catalysts, Expansion, and Violent Reversals", "crude catalyst expansion", "Expose TimesFM crude forecast availability.", "cl_futures", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "TimesFM forecast", "timesfm_crude_catalyst_forecast"),
    ChapterPreset(24, "EUR/USD: Session Handoffs, Rates, and the Dollar Trend", "FX session handoff", "Expose Moirai session-aware EUR/USD forecast availability.", "eurusd_fx", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "Moirai session-aware forecast", "moirai_eurusd_session_forecast"),
    ChapterPreset(25, "Bitcoin: The Trend Cycle in a Market That Never Closes", "Bitcoin 24/7 trend cycle", "Expose LightGBM Bitcoin lifecycle model availability.", "bitcoin", COMMON_OBJECTS, COMMON_PANEL_FIELDS, "LightGBM lifecycle/exhaustion/reversal classifier", "lightgbm_btc_lifecycle"),
]

CHAPTER_BY_NUMBER = {preset.chapter: preset for preset in CHAPTER_PRESETS}


def get_chapter_preset(chapter: int) -> ChapterPreset:
    return CHAPTER_BY_NUMBER.get(int(chapter), CHAPTER_BY_NUMBER[16])


def chapter_choices() -> list[str]:
    return [f"{preset.chapter} - {preset.title}" for preset in CHAPTER_PRESETS]


def parse_chapter_choice(value: str) -> int:
    try:
        return int(str(value).split("-", 1)[0].strip())
    except Exception:
        return 16
