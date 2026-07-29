from __future__ import annotations

from datetime import datetime, timezone
from importlib import import_module
from typing import Protocol

from intraday_trend_navigator.analysis.models import EvidenceItem, LIFECYCLE_STATES, ModelHealth, ModelRequest, ModelResult


class ModelAdapter(Protocol):
    model_id: str
    supported_markets: set[str]
    required_features: list[str]

    def load(self) -> None: ...
    def validate_input(self, request: ModelRequest) -> list[str]: ...
    def predict(self, request: ModelRequest) -> ModelResult: ...
    def explain(self, result: ModelResult) -> list[EvidenceItem]: ...
    def health(self) -> ModelHealth: ...


class BaseUnavailableAdapter:
    model_id = "base_unavailable"
    supported_markets: set[str] = set()
    required_features: list[str] = []
    package_name = ""
    model_version = "unloaded"
    role = "External model adapter."

    def __init__(self) -> None:
        self._status = "not_loaded"
        self._reason = "load() has not been called."

    def load(self) -> None:
        if not self.package_name:
            self._status = "model_unavailable"
            self._reason = "No package configured for this adapter."
            return
        try:
            module = import_module(self.package_name)
            self.model_version = str(getattr(module, "__version__", "installed"))
            self._status = "available"
            self._reason = "Dependency is importable. A trained checkpoint must still be configured by the user."
        except Exception as exc:
            self._status = "model_unavailable"
            self._reason = f"Missing dependency or checkpoint: {exc}"

    def validate_input(self, request: ModelRequest) -> list[str]:
        warnings: list[str] = []
        if request.market_profile not in self.supported_markets:
            warnings.append(f"{self.model_id} is not assigned to {request.market_profile}.")
        for feature in self.required_features:
            if feature not in request.features:
                warnings.append(f"Missing feature: {feature}")
        return warnings

    def predict(self, request: ModelRequest) -> ModelResult:
        if self._status == "not_loaded":
            self.load()
        warnings = self.validate_input(request)
        if self._status != "available":
            return self._unavailable_result(request, warnings)
        return self._unavailable_result(request, warnings + ["No trained checkpoint path is configured; real inference is unavailable in the public MVP."])

    def explain(self, result: ModelResult) -> list[EvidenceItem]:
        return result.explanations

    def health(self) -> ModelHealth:
        return ModelHealth(self.model_id, self._status, self.model_version, self._reason, [self.role, "No output is fabricated when unavailable."])

    def _unavailable_result(self, request: ModelRequest, warnings: list[str]) -> ModelResult:
        return ModelResult(
            model_id=self.model_id,
            model_version=self.model_version,
            market_profile=request.market_profile,
            inference_timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            input_window=len(request.bars),
            forecast_horizon=request.forecast_horizon,
            lifecycle_probabilities={state: 0.0 for state in LIFECYCLE_STATES},
            median_forecast=[],
            quantiles={},
            directional_confidence=0.0,
            uncertainty=1.0,
            explanations=[EvidenceItem("model_status", "model_unavailable", 0.0, self._reason)],
            warnings=warnings,
            limitations=[self.role, "Adapter returns explicit unavailable status until the user installs dependencies and configures a real artifact."],
            status="model_unavailable",
            failure_reason=self._reason,
        )


class XGBoostLifecycleAdapter(BaseUnavailableAdapter):
    model_id = "xgboost_lifecycle_exhaustion"
    supported_markets = {"us_equity"}
    required_features = ["channel_score", "exhaustion_score", "volume_ratio", "gap_percent"]
    package_name = "xgboost"
    role = "Chapter 21 lifecycle and exhaustion classifier for one liquid U.S. stock."


class ChronosBoltForecastAdapter(BaseUnavailableAdapter):
    model_id = "chronos_bolt_es_forecast"
    supported_markets = {"es_futures"}
    required_features = ["close_window", "overnight_range", "cash_session_position"]
    package_name = "chronos"
    role = "Chapter 22 ES probabilistic short-horizon path forecast."


class TimesFMCrudeAdapter(BaseUnavailableAdapter):
    model_id = "timesfm_crude_catalyst_forecast"
    supported_markets = {"cl_futures"}
    required_features = ["close_window", "volatility_regime", "event_window"]
    package_name = "timesfm"
    role = "Chapter 23 crude post-compression and post-catalyst forecast path."


class MoiraiFxAdapter(BaseUnavailableAdapter):
    model_id = "moirai_eurusd_session_forecast"
    supported_markets = {"eurusd_fx"}
    required_features = ["close_window", "session_label", "rate_context"]
    package_name = "uni2ts"
    role = "Chapter 24 EUR/USD probabilistic session-aware forecast."


class LightGBMBitcoinAdapter(BaseUnavailableAdapter):
    model_id = "lightgbm_btc_lifecycle"
    supported_markets = {"bitcoin"}
    required_features = ["channel_score", "exhaustion_score", "volume_ratio", "operating_window"]
    package_name = "lightgbm"
    role = "Chapter 25 Bitcoin 24/7 lifecycle, expansion, exhaustion, and reversal classifier."


class NaiveBaselineAdapter:
    model_id = "deterministic_naive_baseline"
    supported_markets = {"us_equity", "es_futures", "cl_futures", "eurusd_fx", "bitcoin", "generic"}
    required_features: list[str] = []
    model_version = "0.1.0"

    def load(self) -> None:
        return None

    def validate_input(self, request: ModelRequest) -> list[str]:
        return [] if request.bars else ["No bars supplied."]

    def predict(self, request: ModelRequest) -> ModelResult:
        closes = [float(bar["close"]) for bar in request.bars if "close" in bar]
        last = closes[-1] if closes else 0.0
        drift = (closes[-1] - closes[max(0, len(closes) - 12)]) / max(abs(closes[max(0, len(closes) - 12)]), 1e-9) if len(closes) > 12 else 0.0
        step = last * max(min(drift / max(request.forecast_horizon, 1), 0.001), -0.001)
        median = [round(last + step * (idx + 1), 6) for idx in range(request.forecast_horizon)]
        width = abs(last) * 0.002
        return ModelResult(
            self.model_id,
            self.model_version,
            request.market_profile,
            datetime.now(timezone.utc).isoformat(timespec="seconds"),
            len(request.bars),
            request.forecast_horizon,
            {},
            median,
            {"q10": [round(x - width, 6) for x in median], "q90": [round(x + width, 6) for x in median]},
            min(abs(drift) * 10, 0.65),
            0.35,
            [EvidenceItem("baseline", "deterministic", 0.1, "Transparent naive scenario for tests and offline demos; not counted as a required model.")],
            [],
            ["Baseline is deterministic and not one of the five required model adapters."],
            "ok",
        )

    def explain(self, result: ModelResult) -> list[EvidenceItem]:
        return result.explanations

    def health(self) -> ModelHealth:
        return ModelHealth(self.model_id, "available", self.model_version, "Deterministic baseline loaded.", ["Not a predictive AI model."])


REQUIRED_MODEL_MAP = {
    21: XGBoostLifecycleAdapter,
    22: ChronosBoltForecastAdapter,
    23: TimesFMCrudeAdapter,
    24: MoiraiFxAdapter,
    25: LightGBMBitcoinAdapter,
}


def default_model_registry() -> dict[str, ModelAdapter]:
    adapters = [XGBoostLifecycleAdapter(), ChronosBoltForecastAdapter(), TimesFMCrudeAdapter(), MoiraiFxAdapter(), LightGBMBitcoinAdapter(), NaiveBaselineAdapter()]
    return {adapter.model_id: adapter for adapter in adapters}


def adapter_for_chapter(chapter: int) -> ModelAdapter:
    cls = REQUIRED_MODEL_MAP.get(chapter)
    return cls() if cls else NaiveBaselineAdapter()


def load_custom_adapter(dotted_path: str) -> ModelAdapter:
    module_name, class_name = dotted_path.rsplit(".", 1)
    cls = getattr(import_module(module_name), class_name)
    adapter = cls()
    required = ["model_id", "supported_markets", "required_features", "load", "validate_input", "predict", "explain", "health"]
    missing = [name for name in required if not hasattr(adapter, name)]
    if missing:
        raise TypeError(f"Custom adapter {dotted_path} is missing required members: {', '.join(missing)}")
    return adapter
