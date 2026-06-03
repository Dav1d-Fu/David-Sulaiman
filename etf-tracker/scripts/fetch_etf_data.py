#!/usr/bin/env python3
"""拉取 ETF 池近 N 个交易日涨幅。"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import date, timedelta
from io import StringIO
from pathlib import Path
from typing import Any, Iterable

import yaml
from dotenv import dotenv_values

from fetch_etf_holdings import (
    enrich_holdings_with_industry,
    fetch_etf_top_holdings,
    load_sw_industry_map,
    ticker_to_fund_symbol,
)
from workspace_paths import (
    find_workspace_root,
    resolve_config_dir,
    resolve_config_path,
    resolve_env_path,
    resolve_pool_path,
)

CN_SUFFIXES = (".SH", ".SZ")
_LAST_TUSHARE_CALL = 0.0
TUSHARE_MIN_INTERVAL = 61.0
AKSHARE_REQUEST_INTERVAL = 0.35
REQUIRED_POOL_COLUMNS = (
    "ticker",
    "name",
    "market",
    "category",
    "benchmark",
    "research topic",
    "display code",
)


def configure_stdio() -> None:
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def env_flag(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name, "").strip().lower()
    if not raw:
        return default
    return raw in {"1", "true", "yes", "on"}


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Expected mapping in {path}")
    return data


def load_env(env_path: Path) -> None:
    if not env_path.is_file():
        log(f"Warning: {env_path} not found")
        return
    raw_text = env_path.read_text(encoding="utf-8-sig")
    parsed = dotenv_values(stream=StringIO(raw_text))
    for key, value in parsed.items():
        if value is not None and key not in os.environ:
            os.environ[key] = value


def normalize_header(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().lower())


def parse_markdown_row(line: str) -> list[str] | None:
    stripped = line.strip()
    if not stripped.startswith("|") or not stripped.endswith("|"):
        return None
    return [cell.strip() for cell in stripped.strip("|").split("|")]


def is_separator_row(cells: Iterable[str]) -> bool:
    return all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in cells)


def parse_pool(pool_path: Path) -> list[dict[str, str]]:
    if not pool_path.is_file():
        raise FileNotFoundError(f"Pool file not found: {pool_path}")

    entries: list[dict[str, str]] = []
    headers: list[str] | None = None

    with pool_path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            cells = parse_markdown_row(line)
            if cells is None:
                headers = None
                continue

            normalized = [normalize_header(cell) for cell in cells]
            if headers is None:
                if all(column in normalized for column in REQUIRED_POOL_COLUMNS):
                    headers = list(normalized)
                continue

            if is_separator_row(cells):
                continue

            if len(cells) != len(headers):
                log(f"Warning: skip malformed row at {pool_path}:{line_number}")
                continue

            row = dict(zip(headers, cells))
            ticker = row["ticker"].strip().upper()
            if not ticker or ticker.startswith("TICKER"):
                continue

            entries.append(
                {
                    "ticker": ticker,
                    "name": row["name"].strip(),
                    "market": row["market"].strip(),
                    "category": row["category"].strip(),
                    "benchmark": row["benchmark"].strip(),
                    "research_topic": row["research topic"].strip(),
                    "display_code": row["display code"].strip(),
                    "tier": row.get("tier", "").strip(),
                    "notes": row.get("notes", "").strip(),
                }
            )

    if not entries:
        log(f"Warning: no pool entries in {pool_path}")
    return entries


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


def ticker_to_sina_symbol(ticker: str) -> str | None:
    if ticker.endswith(".SH"):
        return f"sh{ticker[:-3]}"
    if ticker.endswith(".SZ"):
        return f"sz{ticker[:-3]}"
    return None


def bars_from_frame(frame: Any, lookback: int, date_candidates: tuple[str, ...], close_candidates: tuple[str, ...]) -> list[dict[str, Any]]:
    if frame is None or frame.empty:
        return []

    date_col = next((col for col in date_candidates if col in frame.columns), None)
    close_col = next((col for col in close_candidates if col in frame.columns), None)
    if date_col is None or close_col is None:
        return []

    bars: list[dict[str, Any]] = []
    for _, row in frame.iterrows():
        close = parse_float(row.get(close_col))
        if close is None:
            continue
        trade_date = str(row.get(date_col, "")).replace("-", "")[:8]
        if len(trade_date) != 8:
            continue
        bars.append({"trade_date": trade_date, "close": close})

    bars.sort(key=lambda item: item["trade_date"])
    return bars[-(lookback + 1) :]


def load_tushare_client(token: str) -> Any | None:
    if not token:
        return None
    try:
        import tushare as ts  # type: ignore
    except ImportError as exc:
        log(f"Warning: tushare not installed: {exc}")
        return None
    try:
        return ts.pro_api(token)
    except Exception as exc:  # noqa: BLE001
        log(f"Warning: tushare init failed: {exc}")
        return None


def _wait_tushare_rate_limit() -> None:
    global _LAST_TUSHARE_CALL
    elapsed = time.time() - _LAST_TUSHARE_CALL
    if _LAST_TUSHARE_CALL and elapsed < TUSHARE_MIN_INTERVAL:
        time.sleep(TUSHARE_MIN_INTERVAL - elapsed)
    _LAST_TUSHARE_CALL = time.time()


def fetch_tushare_closes(client: Any, ticker: str, lookback: int) -> list[dict[str, Any]]:
    _wait_tushare_rate_limit()
    end_date = date.today()
    start_date = end_date - timedelta(days=max(lookback * 3, 20))
    start_text = start_date.strftime("%Y%m%d")
    end_text = end_date.strftime("%Y%m%d")
    frame = None
    try:
        if ticker.endswith(CN_SUFFIXES):
            frame = client.fund_daily(ts_code=ticker, start_date=start_text, end_date=end_text)
            if frame is None or frame.empty:
                frame = client.daily(ts_code=ticker, start_date=start_text, end_date=end_text)
        else:
            return []
    except Exception as exc:  # noqa: BLE001
        log(f"Warning: tushare fund_daily failed for {ticker}: {exc}")
        return []

    return bars_from_frame(frame.sort_values("trade_date", ascending=True), lookback, ("trade_date",), ("close",))


def fetch_akshare_sina_closes(ticker: str, lookback: int, ak: Any) -> list[dict[str, Any]]:
    sina_symbol = ticker_to_sina_symbol(ticker)
    if sina_symbol is None:
        return []

    end_date = date.today()
    start_date = end_date - timedelta(days=max(lookback * 3, 20))
    start_text = start_date.strftime("%Y%m%d")
    end_text = end_date.strftime("%Y%m%d")

    try:
        frame = ak.fund_etf_hist_sina(symbol=sina_symbol)
    except Exception as exc:  # noqa: BLE001
        log(f"Warning: akshare sina failed for {ticker}: {exc}")
        return []

    if frame is None or frame.empty:
        return []

    frame = frame.sort_values("date")
    frame["date"] = frame["date"].astype(str).str.replace("-", "", regex=False)
    frame = frame[(frame["date"] >= start_text) & (frame["date"] <= end_text)]
    return bars_from_frame(frame, lookback, ("date",), ("close",))


def fetch_akshare_em_closes(ticker: str, lookback: int, ak: Any) -> list[dict[str, Any]]:
    symbol = ticker.split(".")[0]
    end_date = date.today()
    start_date = end_date - timedelta(days=max(lookback * 3, 20))

    frame = None
    for attempt in range(3):
        try:
            frame = ak.fund_etf_hist_em(
                symbol=symbol,
                period="daily",
                start_date=start_date.strftime("%Y%m%d"),
                end_date=end_date.strftime("%Y%m%d"),
                adjust="",
            )
            break
        except Exception as exc:  # noqa: BLE001
            if attempt == 2:
                log(f"Warning: akshare em failed for {ticker}: {exc}")
                return []
            time.sleep(1.5 * (attempt + 1))

    return bars_from_frame(frame, lookback, ("日期", "date"), ("收盘", "close"))


def fetch_akshare_closes(ticker: str, lookback: int) -> tuple[list[dict[str, Any]], str]:
    if not env_flag("ENABLE_AKSHARE", default=True):
        return [], ""

    try:
        import akshare as ak  # type: ignore
    except ImportError as exc:
        log(f"Warning: akshare not installed: {exc}")
        return [], ""

    bars = fetch_akshare_sina_closes(ticker, lookback, ak)
    if bars:
        return bars, "akshare:sina"

    bars = fetch_akshare_em_closes(ticker, lookback, ak)
    if bars:
        return bars, "akshare:em"

    return [], ""


def compute_weekly_change(bars: list[dict[str, Any]], lookback: int) -> dict[str, Any] | None:
    if len(bars) < lookback + 1:
        return None
    start_bar = bars[-(lookback + 1)]
    end_bar = bars[-1]
    start_close = start_bar["close"]
    end_close = end_bar["close"]
    if not start_close:
        return None
    change_pct = (end_close - start_close) / start_close * 100
    return {
        "period_start": start_bar["trade_date"],
        "period_end": end_bar["trade_date"],
        "start_close": start_close,
        "end_close": end_close,
        "weekly_change_pct": round(change_pct, 2),
        "latest_trade_date": end_bar["trade_date"],
    }


def fetch_etf_weekly(
    entry: dict[str, str],
    lookback: int,
    client: Any | None,
    *,
    top_n: int = 10,
    industry_map: dict[str, dict[str, str]] | None = None,
    fetch_holdings: bool = True,
    ak: Any | None = None,
) -> dict[str, Any]:
    ticker = entry["ticker"]
    bars, source = fetch_akshare_closes(ticker, lookback)

    if not bars and client is not None and env_flag("ENABLE_TUSHARE", default=False):
        bars = fetch_tushare_closes(client, ticker, lookback)
        if bars:
            source = "tushare"

    payload: dict[str, Any] = {
        **entry,
        "source": source,
        "error": None,
        "top_holdings": [],
        "holdings_as_of": None,
        "holdings_source": None,
        "holdings_error": None,
    }
    if not bars:
        payload["error"] = "no price data"
    else:
        stats = compute_weekly_change(bars, lookback)
        if stats is None:
            payload["error"] = "insufficient bars for lookback"
        else:
            payload.update(stats)

    if fetch_holdings:
        holdings_payload = fetch_etf_top_holdings(
            ticker_to_fund_symbol(ticker),
            top_n=top_n,
            ak=ak,
        )
        payload.update(holdings_payload)
        if industry_map is not None and payload.get("top_holdings"):
            payload["top_holdings"] = enrich_holdings_with_industry(
                payload["top_holdings"],
                industry_map,
            )

    return payload


def fetch_all(config_dir: Path, lookback: int | None = None) -> dict[str, Any]:
    config_path = resolve_config_path(config_dir)
    pool_path = resolve_pool_path(config_dir)
    env_path = resolve_env_path(config_dir)

    config = load_yaml(config_path)
    tracking = config.get("tracking") or {}
    if lookback is None:
        lookback = int(tracking.get("lookback_days", 5))

    load_env(env_path)
    client = None
    if env_flag("ENABLE_TUSHARE", default=False):
        token = os.environ.get("TUSHARE_TOKEN", "").strip()
        client = load_tushare_client(token)

    data_cfg = config.get("data") or {}
    industry_cfg = data_cfg.get("industry") or {}
    modules = config.get("modules") or {}
    top_n = int(tracking.get("holdings_top_n", 10))
    fetch_holdings = bool(modules.get("top_holdings", True))
    cache_days = int(industry_cfg.get("cache_days", 7))

    industry_map: dict[str, dict[str, str]] | None = None
    ak = None
    if fetch_holdings and env_flag("ENABLE_AKSHARE", default=True):
        try:
            import akshare as ak  # type: ignore
        except ImportError as exc:
            log(f"Warning: akshare not installed for holdings: {exc}")
        else:
            industry_map = load_sw_industry_map(
                cache_days=cache_days,
                workspace_root=find_workspace_root(Path(__file__).resolve().parent),
                log_fn=log,
            )

    pool = parse_pool(pool_path)
    results: list[dict[str, Any]] = []
    for index, entry in enumerate(pool):
        results.append(
            fetch_etf_weekly(
                entry,
                lookback,
                client,
                top_n=top_n,
                industry_map=industry_map,
                fetch_holdings=fetch_holdings,
                ak=ak,
            )
        )
        if index + 1 < len(pool):
            time.sleep(AKSHARE_REQUEST_INTERVAL)

    valid = [row for row in results if row.get("weekly_change_pct") is not None]
    period_start = min((row["period_start"] for row in valid), default="")
    period_end = max((row["period_end"] for row in valid), default="")

    return {
        "lookback_days": lookback,
        "period_start": period_start,
        "period_end": period_end,
        "as_of": date.today().isoformat(),
        "etfs": results,
    }


def main() -> int:
    configure_stdio()
    parser = argparse.ArgumentParser(description="Fetch ETF weekly returns")
    parser.add_argument("--json", action="store_true", help="Print JSON to stdout")
    parser.add_argument("--lookback", type=int, default=None, help="Trading days lookback")
    args = parser.parse_args()

    root = find_workspace_root(Path(__file__).resolve().parent)
    payload = fetch_all(resolve_config_dir(root), lookback=args.lookback)

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(json.dumps({"etf_count": len(payload["etfs"]), **payload}, ensure_ascii=False))

    failed = sum(1 for row in payload["etfs"] if row.get("error"))
    return 0 if failed < len(payload["etfs"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
