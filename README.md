# AI Intraday Trend Navigator

A free local web app for educational intraday trend research inspired by *Master Intraday Trends With AI*.

The app analyzes 30-minute, 15-minute, and 5-minute charts independently, then combines their evidence into an explainable decision panel. It draws validated parallel trend channels, support/resistance, VWAP, Fibonacci retracements/extensions, tight scenario forecasts, invalidation, and targets. It exports charts, CSV tables, JSON summaries, Markdown, and Word reports.

This is an educational research and paper-planning tool. It does not connect to brokers, place live trades, or automate live trading.

## What It Includes

- Chapter-aware workflow for all 25 book chapters.
- 30m Trend Map, 15m Active Setup, and 5m Trade Execution profiles.
- Lifecycle states: compression, initial_expansion, established_trend, extended_trend, exhaustion_developing, transition, confirmed_reversal, new_balance.
- Permitted actions: wait, enter, hold, reduce, exit, reverse, avoid.
- Risk states: normal, caution, restricted, recovery, shutdown.
- Extension interfaces for XGBoost, Chronos-Bolt, TimesFM, Moirai, LightGBM, and custom models. The built-in chapter adapters report `model_unavailable` until real inference is implemented in an adapter.
- Offline sample connector that uses deterministic synthetic educational OHLCV and watermarks outputs.
- Word and Markdown report generation with charts, profiles, decision, setup, model, lifecycle, levels, Fibonacci, and explainable analysis sections.

## Windows Quick Start

Install Python 3.10 or newer first. Python 3.12 is recommended.

1. Download Python from <https://www.python.org/downloads/windows/>.
2. During install, check **Add python.exe to PATH**.
3. Close and reopen PowerShell or Command Prompt.
4. Confirm Python is available:

```powershell
python --version
```

Then run one file:

```powershell
cd "C:\path\to\IntraDayTrader"
.\run_app.bat
```

`run_app.bat` will:

- Find Python using `py`, `python`, or `python3`.
- Create `.venv` if it does not exist.
- Install or update the required Python libraries from `requirements.txt`.
- Install this app into the virtual environment.
- Start AI Intraday Trend Navigator and open [http://127.0.0.1:8765/](http://127.0.0.1:8765/) in your default browser.

Choose a chapter and symbol, then select **Run analysis**. Use the result tabs to view the 30m, 15m, and 5m charts, inspect the decision and model output, and download files. Word and Markdown reports are available at the top of the results. Keep the terminal open while using the dashboard and press `Ctrl+C` to stop the local server.

If Python is missing or too old, the batch file stops and shows the Python download/PATH instructions. It will not print a false success message.

## Linux Quick Start

Install Python 3.12 and its `venv` support through your distribution. Run these commands from the repository root.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install '.[dev]'
.venv/bin/python -m pytest
.venv/bin/python -m intraday_trend_navigator --no-browser
```

Open [the dashboard](http://127.0.0.1:8765/) in a browser on the same computer. Press `Ctrl+C` in the terminal to stop it. The Tkinter desktop launcher and executable build are Windows entry points. Linux runs the dashboard or the analysis directly.

## Setup Only

If you want to install dependencies without launching the app:

```powershell
.\setup_windows.bat
```

## Manual Run

After the environment exists, you can also run:

```powershell
.\.venv\Scripts\python.exe -m intraday_trend_navigator
```

Use `--port 8766` if the default port is in use, `--no-browser` to keep the browser from opening automatically, or `--desktop` to launch the legacy Windows interface. The web dashboard listens on the local computer.

## Offline and Headless Analysis

Install the dependencies before going offline. The Windows batch launcher runs `pip`, so use the virtual environment's Python directly after setup. With the default `sample` connector and no custom adapters configured, analysis and report generation run without network access, a display server, credentials, or trained model weights. Run the following with the virtual environment's Python.

```python
from intraday_trend_navigator.analysis.engine import run_full_analysis

result = run_full_analysis("SPY", chapter=16)
print(result.output_dir)
```

## Data Connectors

Default `DATA_CONNECTOR=sample` uses deterministic synthetic educational data so the public app works offline.

Optional `DATA_CONNECTOR=yahoo` can be used for personal demo research where allowed by vendor terms. Commercial or client-facing use must replace the connector with licensed market data.

Set recognized options through the process environment, a local `.env`, or `appsettings.json`, in that priority order. See the two example files. Keep local credentials and downloaded data outside Git.

The app does not fabricate unavailable market internals. If a data source does not provide breadth/internal data, reports must mark it unavailable.

## Model Extension

Add a custom model by implementing the adapter protocol in `src/intraday_trend_navigator/analysis/model_adapters.py`, then set:

```text
CUSTOM_MODEL_ADAPTERS=your_package.your_module.YourAdapter
```

Adapters must return the same `ModelResult` schema whether inference succeeds or fails. Configure only trusted adapter code and supply any adapter-specific settings through the process environment.

## Outputs

Each run writes to `outputs/<SYMBOL>_<timestamp>/` with:

- `figures/` PNG charts
- `tables/` CSV decision, model, levels, Fibonacci, ledger, and journal tables
- `json/` decision and model output
- `reports/` Markdown and Word reports with public-facing analysis sections
- `logs/` run metadata

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## Disclaimer

This app is for educational, research, planning, simulation, and paper-trading practice only. It is not financial, investment, tax, legal, or trading advice. Trading involves substantial risk, including possible loss of principal. No forecast, score, chart annotation, setup, entry, stop, target, or risk calculation guarantees any outcome.

