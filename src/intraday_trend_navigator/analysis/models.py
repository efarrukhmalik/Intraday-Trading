from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

LIFECYCLE_STATES = [
    "compression",
    "initial_expansion",
    "established_trend",
    "extended_trend",
    "exhaustion_developing",
    "transition",
    "confirmed_reversal",
    "new_balance",
]
PERMITTED_ACTIONS = ["wait", "enter", "hold", "reduce", "exit", "reverse", "avoid"]
RISK_STATES = ["normal", "caution", "restricted", "recovery", "shutdown"]


@dataclass
class EvidenceItem:
    label: str
    value: str
    weight: float = 0.0
    explanation: str = ""


@dataclass
class Pivot:
    timestamp: str
    index: int
    price: float
    kind: str
    confirmed_at_index: int
    strength: float


@dataclass
class HorizontalLevel:
    price: float
    kind: str
    confidence: float
    touches: int
    source: str
    last_touch: str = ""


@dataclass
class TrendChannel:
    identifier: str
    direction: str
    slope: float
    intercept: float
    width: float
    score: float
    quality: str
    x: list[float] = field(default_factory=list)
    mid: list[float] = field(default_factory=list)
    upper: list[float] = field(default_factory=list)
    lower: list[float] = field(default_factory=list)
    color: str = "blue"
    evidence: list[EvidenceItem] = field(default_factory=list)
    rejection_reason: str = ""


@dataclass
class FibAnchor:
    label: str
    timestamp: str
    price: float
    reason: str


@dataclass
class FibLevel:
    level_type: str
    ratio: float
    price: float
    label: str
    confluence: bool = False
    evidence: list[str] = field(default_factory=list)


@dataclass
class FibonacciAnalysis:
    direction: str
    anchors: list[FibAnchor]
    retracements: list[FibLevel]
    extensions: list[FibLevel]
    warnings: list[str] = field(default_factory=list)


@dataclass
class LifecycleAssessment:
    state: str
    direction: str
    confidence: float
    trend_number: int
    trend_age_bars: int
    evidence: list[EvidenceItem] = field(default_factory=list)


@dataclass
class ExhaustionAssessment:
    score: float
    action_bias: str
    components: dict[str, float]
    evidence: list[EvidenceItem] = field(default_factory=list)


@dataclass
class ModelHealth:
    model_id: str
    status: str
    version: str = ""
    reason: str = ""
    limitations: list[str] = field(default_factory=list)


@dataclass
class ModelRequest:
    symbol: str
    market_profile: str
    chapter: int
    bars: list[dict[str, Any]]
    features: dict[str, Any]
    forecast_horizon: int = 12


@dataclass
class ModelResult:
    model_id: str
    model_version: str
    market_profile: str
    inference_timestamp: str
    input_window: int
    forecast_horizon: int
    lifecycle_probabilities: dict[str, float]
    median_forecast: list[float]
    quantiles: dict[str, list[float]]
    directional_confidence: float
    uncertainty: float
    explanations: list[EvidenceItem]
    warnings: list[str]
    limitations: list[str]
    status: str
    failure_reason: str = ""


@dataclass
class RiskAssessment:
    risk_state: str
    permitted: bool
    reason_code: str
    explanation: str
    position_size: float
    max_planned_loss: float


@dataclass
class DecisionPanel:
    current_direction: str
    lifecycle_state: str
    trend_number: int
    trend_age: int
    phase_confidence: float
    channel_quality: str
    nearest_support: float | None
    channel_midpoint: float | None
    nearest_resistance: float | None
    entry_or_wait_zone: str
    structural_invalidation: float | None
    first_target: float | None
    primary_target: float | None
    fibonacci_context: str
    remaining_opportunity: float | None
    exhaustion_score: float
    transition_trigger: str
    reversal_confirmation_trigger: str
    profit_protection_action: str
    permitted_action: str
    risk_state_permission: str
    evidence_for: list[EvidenceItem] = field(default_factory=list)
    invalidation_evidence: list[EvidenceItem] = field(default_factory=list)


@dataclass
class TrendEpisode:
    trend_number: int
    direction: str
    start_timestamp: str
    confirmation_timestamp: str = ""
    maturity_timestamp: str = ""
    termination_timestamp: str = ""
    channel_identifier: str = ""
    maximum_favorable_excursion: float = 0.0
    first_exhaustion_warning: str = ""
    transition_evidence: list[str] = field(default_factory=list)
    confirmed_reversal_evidence: list[str] = field(default_factory=list)
    management_actions: list[str] = field(default_factory=list)
    final_outcome: str = ""
    giveback: float = 0.0


@dataclass
class SessionTrendLedger:
    symbol: str
    session_date: str
    episodes: list[TrendEpisode]


@dataclass
class PaperTrade:
    symbol: str
    market: str
    trend_number: int
    lifecycle_state: str
    direction: str
    entry_reason: str
    entry_zone: str
    structural_invalidation: float | None
    first_target: float | None
    primary_target: float | None
    position_size: float
    max_planned_loss: float
    risk_state: str
    model_id: str
    notes: str = ""


@dataclass
class ChapterPreset:
    chapter: int
    title: str
    visual_objective: str
    learning_objective: str
    market_profile: str
    required_chart_objects: list[str]
    required_panel_fields: list[str]
    model_requirement: str
    default_model_id: str = ""


@dataclass
class DataQualityReport:
    symbol: str
    profile: str
    source: str
    row_count: int
    last_timestamp: str
    last_close: float | None
    status: str
    notes: list[str] = field(default_factory=list)


@dataclass
class StructureReport:
    symbol: str
    profile: str
    classification: str
    direction: str
    ma_slope: float
    atr_percent: float
    range_percent: float
    score: int
    notes: list[str] = field(default_factory=list)


@dataclass
class RiskResult:
    symbol: str
    asset_class: str
    example_account_size: float
    example_risk_percent: float
    example_entry: float
    example_stop: float
    example_target: float
    risk_dollars: float
    risk_per_unit: float
    position_size: float
    reward_risk: float | None
    final_risk_status: str
    risk_state: str = "normal"
    reason_code: str = "risk_ok"
    notes: list[str] = field(default_factory=list)


@dataclass
class SetupScore:
    symbol: str
    setup_type: str
    setup_score: int
    setup_status: str
    components: dict[str, int]
    notes: list[str] = field(default_factory=list)


@dataclass
class AnalysisResult:
    symbol: str
    safe_symbol: str
    asset_class: str
    output_dir: str
    generated_at: str
    data_source: str
    final_decision: str
    profile_rows: list[dict[str, Any]]
    indicator_rows: list[dict[str, Any]]
    setup_risk_rows: list[dict[str, Any]]
    module_rows: list[dict[str, Any]]
    decision_summary: dict[str, Any]
    generated_files: list[str]
    report_path: str
    docx_report_path: str = ""
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)