# Testing

The test suite covers symbol mapping, independent timeframes, pivot confirmation, support/resistance, trend channels, Fibonacci levels, lifecycle/exhaustion scoring, decision schema, model-unavailable schema, replay, and report generation.

Run from the repository root with the development extra installed.

```bash
python -m pytest
```

The suite regenerates synthetic samples in two fresh directories and compares them. The end-to-end engine test clears display and connector overrides, checks that no network connection is attempted, and validates the PNG outputs and report paths. The web test uses Flask's test client to exercise analysis, views, and downloads.
