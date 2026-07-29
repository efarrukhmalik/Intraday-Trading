# Source Requirements

Each timeframe must provide independent OHLCV rows with `timestamp`, `open`, `high`, `low`, `close`, and optional `volume`.

The public default connector is `sample`, which creates deterministic synthetic educational data and marks `is_synthetic=true`. Real market data must come from a licensed connector supplied by the user.

Unavailable market internals or breadth series must be marked unavailable. They must not be inferred or fabricated.
