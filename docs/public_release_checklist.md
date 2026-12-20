# Public Release Checklist

- Run `python -m pytest`.
- Confirm no `.env`, `appsettings.json`, API keys, private data, or model checkpoints are committed.
- Review tracked files under `outputs/`, `sample_outputs/`, `data/market_cache/`, `data/samples/`, and `model_artifacts/`. Commit only placeholders or intentionally curated public examples.
- Confirm README disclaimer and connector notes are present.
- Confirm no brokerage execution or live trading code exists.
