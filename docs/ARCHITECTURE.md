# Architecture

The app is a Tkinter Windows desktop shell over a small Python analysis package.

- `config/` defines timeframes, symbols, chapters, notices, and settings.
- `analysis/` loads data, computes indicators, validates structure, builds channels/Fibonacci, scores lifecycle/exhaustion, applies risk rules, and calls model adapters.
- `charts/` renders white-background PNG charts with no gridlines.
- `reports/` writes Markdown, Word, JSON, and CSV artifacts.
- `journal/` creates paper-trade journal rows only.

No module contains broker credentials, order tickets, or live trading APIs.
