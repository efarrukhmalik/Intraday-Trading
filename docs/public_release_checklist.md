# Public Release Checklist

- Run `python -m pytest`.
- Confirm no `.env`, `appsettings.json`, API keys, or private data are committed.
- Review tracked files under `outputs/`, `sample_outputs/`, `data/market_cache/`, and `data/samples/`. Commit only placeholders or intentionally curated public examples.
- Confirm README disclaimer and connector notes are present.
- Confirm no brokerage execution or live trading code exists.
