#!/usr/bin/env python3
"""
Daily Watchlist - Macro Data Fetcher
Fetches macro market indicators: VIX, major indices, commodities, crypto.

Primary: FMP stable API. Fallbacks: yfinance (ENABLE_YFINANCE=1), AKShare futures (ENABLE_AKSHARE=1).

Usage:
    python fetch_macro_data.py

Output: JSON to stdout. Logs to stderr.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from io import StringIO
from pathlib import Path
from typing import Any

try:
    import requests
except ImportError:
    print("ERROR: requests not installed. Run: pip install requests", file=sys.stderr)
    sys.exit(1)

try:
    import yaml
except ImportError:
    yaml = None  # type: ignore

try:
    from dotenv import dotenv_values
except ImportError:
    print("ERROR: python-dotenv not installed. Run: pip install python-dotenv", file=sys.stderr)
    sys.exit(1)

from workspace_paths import (
    find_workspace_root,
    resolve_config_dir,
    resolve_config_path,
    resolve_env_path,
)


def configure_stdio() -> None:
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


ROOT = find_workspace_root(Path(__file__).resolve().parent)
CONFIG_DIR = resolve_config_dir(ROOT)
ENV_PATH = resolve_env_path(CONFIG_DIR)
CONFIG_PATH = resolve_config_path(CONFIG_DIR)


def load_env_file(env_path: Path) -> None:
    if not env_path.is_file():
        return
    raw_text = env_path.read_text(encoding="utf-8-sig")
    parsed = dotenv_values(stream=StringIO(raw_text))
    for key, value in parsed.items():
        if value is not None and key not in os.environ:
            os.environ[key] = value


load_env_file(ENV_PATH)

FMP_API_KEY = os.getenv("FMP_API_KEY", "")
FMP_BASE = "https://financialmodelingprep.com/stable"
ENABLE_YFINANCE = os.getenv("ENABLE_YFINANCE", "").strip().lower() in ("1", "true", "yes", "on")
ENABLE_AKSHARE = os.getenv("ENABLE_AKSHARE", "").strip().lower() in ("1", "true", "yes", "on")

MACRO_TICKERS = {
    "indices": ["SPY", "QQQ", "IWM"],
    "commodities": ["GLD", "USO", "CLUSD", "BZUSD"],
    "crypto": ["BTCUSD"],
    "volatility": ["VIXY"],
}
VIX_SYMBOL = "^VIX"
VIX_SYMBOL_PARAM = "^VIX"

# FMP key -> yfinance ticker
YFINANCE_MACRO_SYMBOLS: dict[str, str] = {
    "SPY": "SPY",
    "QQQ": "QQQ",
    "IWM": "IWM",
    "GLD": "GLD",
    "USO": "USO",
    "VIXY": "VIXY",
    "BTCUSD": "BTC-USD",
    "CLUSD": "CL=F",
    "BZUSD": "BZ=F",
    VIX_SYMBOL: "^VIX",
}

DEFAULT_AKSHARE_FUTURES: dict[str, str] = {
    "CLUSD": "CL",
    "BZUSD": "OIL",
}


def parse_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace("%", "").replace(",", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def load_akshare_futures_map() -> dict[str, str]:
    if not CONFIG_PATH.is_file() or yaml is None:
        return dict(DEFAULT_AKSHARE_FUTURES)
    try:
        data = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8")) or {}
    except Exception:  # noqa: BLE001
        return dict(DEFAULT_AKSHARE_FUTURES)
    fallback = data.get("macro_fallback") or {}
    custom = fallback.get("akshare_futures") or {}
    if isinstance(custom, dict) and custom:
        return {str(k): str(v) for k, v in custom.items()}
    return dict(DEFAULT_AKSHARE_FUTURES)


def normalize_quote(raw: dict[str, Any], *, symbol: str, source: str) -> dict[str, Any]:
    change_pct = raw.get("changesPercentage")
    if change_pct is None:
        change_pct = raw.get("changePercentage")
    return {
        "symbol": symbol,
        "price": raw.get("price"),
        "change": raw.get("change"),
        "changesPercentage": change_pct,
        "source": source,
    }


def fmp_quote(symbol: str) -> dict[str, Any] | None:
    if not FMP_API_KEY:
        return None
    try:
        response = requests.get(
            f"{FMP_BASE}/quote",
            params={"symbol": symbol, "apikey": FMP_API_KEY},
            timeout=15,
        )
        response.raise_for_status()
        payload = response.json()
    except Exception as exc:  # noqa: BLE001
        print(f"FMP error (quote {symbol}): {exc}", file=sys.stderr)
        return None

    if isinstance(payload, list) and payload and isinstance(payload[0], dict):
        quote = payload[0]
        if quote.get("changesPercentage") is None and quote.get("changePercentage") is not None:
            quote = {**quote, "changesPercentage": quote["changePercentage"]}
        quote["source"] = "fmp"
        return quote
    if isinstance(payload, dict) and payload.get("Error Message"):
        print(f"FMP error (quote {symbol}): {payload.get('Error Message')}", file=sys.stderr)
    return None


def yfinance_quote(symbol: str) -> dict[str, Any] | None:
    yf_symbol = YFINANCE_MACRO_SYMBOLS.get(symbol, symbol)
    try:
        import yfinance as yf  # type: ignore
    except ImportError:
        print("Warning: ENABLE_YFINANCE set but yfinance not installed", file=sys.stderr)
        return None
    try:
        hist = yf.Ticker(yf_symbol).history(period="5d", auto_adjust=False)
        if hist is None or hist.empty:
            return None
        latest = hist.iloc[-1]
        prev_close = float(hist.iloc[-2]["Close"]) if len(hist) >= 2 else None
        close = float(latest["Close"])
        change = (close - prev_close) if prev_close is not None else None
        change_pct = (
            change / prev_close * 100
            if change is not None and prev_close
            else None
        )
        return normalize_quote(
            {
                "price": close,
                "change": change,
                "changesPercentage": change_pct,
            },
            symbol=symbol,
            source="yfinance",
        )
    except Exception as exc:  # noqa: BLE001
        print(f"yfinance error (quote {symbol}): {exc}", file=sys.stderr)
        return None


def akshare_futures_quote(macro_key: str, ak_symbol: str) -> dict[str, Any] | None:
    try:
        import akshare as ak  # type: ignore
    except ImportError:
        print("Warning: ENABLE_AKSHARE set but akshare not installed", file=sys.stderr)
        return None
    try:
        frame = ak.futures_foreign_commodity_realtime(symbol=ak_symbol)
        if frame is None or frame.empty:
            return None
        row = frame.iloc[0]
        price = parse_float(row.get("最新价"))
        change = parse_float(row.get("涨跌额"))
        change_pct = parse_float(row.get("涨跌幅"))
        return normalize_quote(
            {
                "price": price,
                "change": change,
                "changesPercentage": change_pct,
            },
            symbol=macro_key,
            source=f"akshare:{ak_symbol}",
        )
    except Exception as exc:  # noqa: BLE001
        print(f"AKShare error ({ak_symbol} -> {macro_key}): {exc}", file=sys.stderr)
        return None


def fetch_macro_quote(symbol: str, akshare_map: dict[str, str]) -> dict[str, Any] | None:
    quote = fmp_quote(symbol)
    if quote:
        return quote

    # 期货优先 AKShare（外盘实时），再 yfinance
    if ENABLE_AKSHARE and symbol in akshare_map:
        quote = akshare_futures_quote(symbol, akshare_map[symbol])
        if quote:
            print(f"Using AKShare futures for {symbol} ({akshare_map[symbol]})", file=sys.stderr)
            return quote

    if ENABLE_YFINANCE and symbol in YFINANCE_MACRO_SYMBOLS:
        quote = yfinance_quote(symbol)
        if quote:
            print(f"Using yfinance for {symbol}", file=sys.stderr)
            return quote

    return None


def vix_status(vix_value: float | None) -> str:
    if vix_value is None:
        return "Unknown"
    if vix_value < 15:
        return "Optimistic"
    if vix_value < 20:
        return "Normal"
    if vix_value < 30:
        return "Cautious"
    return "Panic"


def build_quote_payload(quote: dict[str, Any] | None, *, label: str | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "price": None,
        "change_pct": None,
        "change": None,
    }
    if label is not None:
        payload["label"] = label
    if quote:
        payload["price"] = quote.get("price")
        payload["change_pct"] = quote.get("changesPercentage")
        payload["change"] = quote.get("change")
        if quote.get("source"):
            payload["source"] = quote.get("source")
    return payload


def main() -> None:
    configure_stdio()

    if not FMP_API_KEY and not ENABLE_YFINANCE and not ENABLE_AKSHARE:
        print(f"ERROR: no macro data source configured in {ENV_PATH}", file=sys.stderr)
        json.dump({"error": "no macro data source"}, sys.stdout)
        sys.exit(1)

    akshare_map = load_akshare_futures_map() if ENABLE_AKSHARE else {}

    result: dict[str, Any] = {
        "macro": {},
        "meta": {
            "timestamp": datetime.now().isoformat(),
            "missing_symbols": [],
            "sources": {
                "fmp": bool(FMP_API_KEY),
                "yfinance": ENABLE_YFINANCE,
                "akshare_futures": ENABLE_AKSHARE,
            },
        },
    }

    print("Fetching VIX...", file=sys.stderr)
    vix_quote = fetch_macro_quote(VIX_SYMBOL_PARAM, akshare_map)
    vix_price = vix_quote.get("price") if vix_quote else None
    result["macro"]["VIX"] = {
        "price": vix_price,
        "change": vix_quote.get("change") if vix_quote else None,
        "change_pct": vix_quote.get("changesPercentage") if vix_quote else None,
        "status": vix_status(vix_price),
    }
    if vix_quote and vix_quote.get("source"):
        result["macro"]["VIX"]["source"] = vix_quote["source"]
    if not vix_quote:
        result["meta"]["missing_symbols"].append(VIX_SYMBOL)

    all_tickers: list[str] = []
    for group in MACRO_TICKERS.values():
        all_tickers.extend(group)

    print(f"Fetching {len(all_tickers)} macro tickers...", file=sys.stderr)
    quote_map: dict[str, dict[str, Any]] = {}
    for ticker in all_tickers:
        quote = fetch_macro_quote(ticker, akshare_map)
        if quote:
            quote_map[ticker] = quote

    for ticker in MACRO_TICKERS["indices"]:
        result["macro"][ticker] = build_quote_payload(quote_map.get(ticker))
        if ticker not in quote_map:
            result["meta"]["missing_symbols"].append(ticker)

    commodity_labels = {
        "GLD": "Gold",
        "USO": "Oil ETF",
        "CLUSD": "WTI Crude",
        "BZUSD": "Brent Crude",
    }
    for ticker in MACRO_TICKERS["commodities"]:
        result["macro"][ticker] = build_quote_payload(
            quote_map.get(ticker),
            label=commodity_labels.get(ticker, ticker),
        )
        if ticker not in quote_map:
            result["meta"]["missing_symbols"].append(ticker)

    wti = quote_map.get("CLUSD", {}).get("price")
    brent = quote_map.get("BZUSD", {}).get("price")
    result["macro"]["BW_spread"] = (
        round(brent - wti, 2)
        if isinstance(wti, (int, float)) and isinstance(brent, (int, float))
        else None
    )

    btc = quote_map.get("BTCUSD")
    result["macro"]["BTC"] = build_quote_payload(btc)
    result["macro"]["BTC"].pop("change", None)
    if "BTCUSD" not in quote_map:
        result["meta"]["missing_symbols"].append("BTCUSD")

    vixy = quote_map.get("VIXY")
    result["macro"]["VIXY"] = build_quote_payload(vixy)
    result["macro"]["VIXY"].pop("change", None)
    if "VIXY" not in quote_map:
        result["meta"]["missing_symbols"].append("VIXY")

    vix_val = result["macro"]["VIX"]["price"]
    spy_change = result["macro"]["SPY"]["change_pct"]
    sentiment = vix_status(vix_val)
    if sentiment != "Unknown" and isinstance(spy_change, (int, float)):
        if spy_change > 1:
            sentiment += ", risk-on"
        elif spy_change < -1:
            sentiment += ", risk-off"

    result["sentiment"] = sentiment
    result["meta"]["requested_symbols"] = len(all_tickers) + 1
    result["meta"]["received_symbols"] = len(quote_map) + (1 if vix_quote else 0)
    result["meta"]["missing_symbols"] = sorted(set(result["meta"]["missing_symbols"]))

    print(
        f"Macro data fetched: {result['meta']['received_symbols']}/{result['meta']['requested_symbols']} symbols",
        file=sys.stderr,
    )
    json.dump(result, sys.stdout, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
