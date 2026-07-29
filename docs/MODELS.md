# Models

The public MVP includes adapter shells for five book-specific model roles:

- Chapter 21: XGBoost lifecycle/exhaustion classifier for U.S. stocks.
- Chapter 22: Chronos-Bolt forecast adapter for ES futures.
- Chapter 23: TimesFM forecast adapter for crude oil.
- Chapter 24: Moirai session-aware forecast adapter for EUR/USD.
- Chapter 25: LightGBM lifecycle/exhaustion/reversal classifier for Bitcoin.

If a dependency or checkpoint is missing, adapters return a schema-valid `ModelResult` with `status=model_unavailable`. The app uses the deterministic baseline only for educational offline scenario display and tests; it is not counted as a trained AI model.

To add a model, implement the `ModelAdapter` protocol and set `CUSTOM_MODEL_ADAPTERS` to the dotted class path.
