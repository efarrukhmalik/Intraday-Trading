# Contributing

Thanks for helping improve AI Intraday Trend Navigator.

## Local Setup

```bat
setup_windows.bat
```

Or manually:

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

For Linux and Python 3.12, follow [Linux Quick Start](README.md#linux-quick-start).

## Run Tests

```bat
python -m pytest
```

## Public-Safe Contribution Rules

- Do not commit API keys, broker credentials, tokens, private files, or private market-data exports.
- Do not add brokerage execution, live order placement, or automated live trading.
- Do not redistribute proprietary market data.
- Keep the optional Yahoo Finance demo connector limited to educational, research, demonstration, and personal analysis workflows.
- Commercial or professional data workflows should use a properly licensed connector and should not silently fall back to the demo connector.

## Pull Request Checklist

- Tests pass with `python -m pytest`.
- Generated folders such as `outputs/`, `data/market_cache/`, `dist/`, and `build/` are not included.
- README/docs are updated when user-facing behavior changes.
- Reports keep the trading-risk disclaimer and data-source notice.
