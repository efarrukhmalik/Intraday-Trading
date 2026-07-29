from __future__ import annotations

DEFAULT_SYMBOLS: list[str] = ["SPY", "ES=F", "CL=F", "EURUSD=X", "BTC-USD", "QQQ", "NVDA", "AMD", "IWM", "AAPL", "MSFT", "TSLA"]

SYMBOL_ASSET_CLASS: dict[str, str] = {
    "SPY": "etf", "QQQ": "etf", "IWM": "etf", "DIA": "etf",
    "NVDA": "stock", "AMD": "stock", "AAPL": "stock", "MSFT": "stock", "TSLA": "stock",
    "ES=F": "futures", "NQ=F": "futures", "CL=F": "futures",
    "EURUSD=X": "forex", "BTC-USD": "crypto", "ETH-USD": "crypto",
}

SYMBOL_MARKET_PROFILE: dict[str, str] = {
    "SPY": "us_equity", "QQQ": "us_equity", "IWM": "us_equity", "NVDA": "us_equity", "AMD": "us_equity", "AAPL": "us_equity", "MSFT": "us_equity", "TSLA": "us_equity",
    "ES=F": "es_futures", "NQ=F": "es_futures", "CL=F": "cl_futures",
    "EURUSD=X": "eurusd_fx", "BTC-USD": "bitcoin", "ETH-USD": "bitcoin",
}

ETF_SYMBOLS = {"SPY", "QQQ", "IWM", "DIA", "XLE", "XLK", "XLF", "TLT", "GLD", "SLV"}


def normalize_symbol(symbol: str) -> str:
    return symbol.strip().upper()


def infer_asset_class(symbol: str) -> str:
    normalized = normalize_symbol(symbol)
    if normalized in SYMBOL_ASSET_CLASS:
        return SYMBOL_ASSET_CLASS[normalized]
    if normalized.endswith("-USD"):
        return "crypto"
    if normalized.endswith("=X"):
        return "forex"
    if normalized.endswith("=F"):
        return "futures"
    if normalized in ETF_SYMBOLS:
        return "etf"
    return "stock" if normalized.isalpha() and 1 <= len(normalized) <= 5 else "unknown"


def infer_market_profile(symbol: str) -> str:
    normalized = normalize_symbol(symbol)
    if normalized in SYMBOL_MARKET_PROFILE:
        return SYMBOL_MARKET_PROFILE[normalized]
    asset = infer_asset_class(normalized)
    if asset in {"stock", "etf"}:
        return "us_equity"
    if asset == "forex":
        return "eurusd_fx"
    if asset == "crypto":
        return "bitcoin"
    if asset == "futures":
        return "es_futures"
    return "generic"