# Architecture

The app serves a local Flask dashboard over the Python analysis package. It renders generated charts and tables in the browser and serves downloads from the completed run folder.

- `app/` provides the browser entry point, dashboard, and download routes.
- `windows_form/` provides the legacy Tkinter interface, available with `--desktop`.
- `config/` defines timeframes, symbols, chapters, notices, and settings.
- `analysis/` loads data, computes indicators, validates structure, builds channels/Fibonacci, scores lifecycle/exhaustion, applies risk rules, and calculates scenarios from recent returns.
- `charts/` renders white-background PNG charts with no gridlines.
- `reports/` writes Markdown, Word, JSON, and CSV artifacts.
- `journal/` creates paper-trade journal rows only.

No module contains broker credentials, order tickets, or live trading APIs.
