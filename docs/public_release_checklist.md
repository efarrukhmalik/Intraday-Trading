# Public Release Checklist

- Run `python -m pytest`.
- Confirm no `.env`, `appsettings.json`, API keys, private data, or model checkpoints are committed.
- Confirm `outputs/`, `sample_outputs/`, `data/market_cache/`, and `model_artifacts/` contain only `.gitkeep` unless intentionally publishing tiny public-safe examples.
- Confirm README disclaimer and connector notes are present.
- Confirm no brokerage execution or live trading code exists.
