# Intraday Trend Navigator

A free local web app for educational intraday trend research inspired by *Master Intraday Trends With AI*.

The app analyzes 30-minute, 15-minute, and 5-minute charts independently, then combines their evidence into an explainable decision panel. It draws validated parallel trend channels, support/resistance, VWAP, Fibonacci retracements/extensions, tight scenario forecasts, invalidation, and targets. It exports charts, CSV tables, JSON summaries, Markdown, and Word reports.

This is an educational research and paper-planning tool. It does not connect to brokers, place live trades, or automate live trading.

## What It Includes

- Chapter-aware workflow for all 25 book chapters.
- 30m Trend Map, 15m Active Setup, and 5m Trade Execution profiles.
- Lifecycle states: compression, initial_expansion, established_trend, extended_trend, exhaustion_developing, transition, confirmed_reversal, new_balance.
- Permitted actions: wait, enter, hold, reduce, exit, reverse, avoid.
- Risk states: normal, caution, restricted, recovery, shutdown.
- Offline sample connector that uses deterministic synthetic educational OHLCV and watermarks outputs.
- Word and Markdown report generation with charts, profiles, decision, setup, scenario, lifecycle, levels, Fibonacci, and explainable analysis sections.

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
- Start Intraday Trend Navigator and open [http://127.0.0.1:8765/](http://127.0.0.1:8765/) in your default browser.

Choose a chapter and symbol, then select **Run analysis**. Use the result tabs to view the 30m, 15m, and 5m charts, inspect the decision and scenario output, and download files. Word and Markdown reports are available at the top of the results. Keep the terminal open while using the dashboard and press `Ctrl+C` to stop the local server.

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

Install the dependencies before going offline. The Windows batch launcher runs `pip`, so use the virtual environment's Python directly after setup. With the default `sample` connector, analysis and report generation run without network access, a display server or credentials. Run the following with the virtual environment's Python.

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

## Scenario calculation

All 25 presets use the same transparent calculation. Each timeframe uses up to 48 recent returns. Mean return is capped at ±0.09% per bar and volatility is bounded between 0.04% and 0.35%. The 12-step band widens with the square root of elapsed bars. It is illustrative and has no calibrated probability. The dashboard and report summarize the 15-minute setup.

## Outputs

Each run writes to `outputs/<SYMBOL>_<timestamp>/` with:

- `figures/` PNG charts
- `tables/` CSV decision, scenario, levels, Fibonacci, ledger, and journal tables
- `json/` decision and scenario output
- `reports/` Markdown and Word reports with public-facing analysis sections
- `logs/` run metadata

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## Disclaimer

This app is for educational, research, planning, simulation, and paper-trading practice only. It is not financial, investment, tax, legal, or trading advice. Trading involves substantial risk, including possible loss of principal. No forecast, score, chart annotation, setup, entry, stop, target, or risk calculation guarantees any outcome.


## Data boundaries and upgrades

For an offline run, start in a fresh directory with the default sample connector. A sample CSV that already exists is reused. Keep sample files separate from external data. Do not include downloaded data, local configuration or output folders in a shared archive. The commercial connector is an unimplemented placeholder.

For a separate personal Linux demo with network access and appropriate data rights, run `DATA_CONNECTOR=yahoo python -m intraday_trend_navigator --no-browser`. This setting applies only to that process. Check the source label for cached results.

The Scenario tab replaces the former extension panel. New runs write `tables/scenario_summary.csv` and a `scenario` object in the decision summary. Regenerate older reports in a fresh output directory to use this schema.
