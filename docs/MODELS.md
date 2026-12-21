# Models

The public MVP includes adapter shells for five book-specific model roles:

- Chapter 21: XGBoost lifecycle/exhaustion classifier for U.S. stocks.
- Chapter 22: Chronos-Bolt forecast adapter for ES futures.
- Chapter 23: TimesFM forecast adapter for crude oil.
- Chapter 24: Moirai session-aware forecast adapter for EUR/USD.
- Chapter 25: LightGBM lifecycle/exhaustion/reversal classifier for Bitcoin.

The built-in adapter shells return a schema-valid `ModelResult` with `status=model_unavailable`, even when their libraries are installed. The deterministic baseline produces educational scenarios without a trained model. The optional `models` extra installs XGBoost and LightGBM for adapter development. No model library or checkpoint is required for base installation.

To add a model, implement the `ModelAdapter` protocol and set `CUSTOM_MODEL_ADAPTERS` to the dotted class path. The application imports and runs this code in its own process. Use trusted packages and review each model and checkpoint license before distribution.
