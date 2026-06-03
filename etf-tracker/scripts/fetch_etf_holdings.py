#!/usr/bin/env python3
"""拉取 ETF 前十大持仓并映射申万一级/二级行业。"""

from __future__ import annotations

import json
import re
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from workspace_paths import find_workspace_root

AKSHARE_REQUEST_INTERVAL = 0.35
CACHE_FILENAME = "sw_industry_map.json"


def resolve_cache_dir(workspace_root: Path | None = None) -> Path:
    root = workspace_root or find_workspace_root(Path(__file__).resolve().parent)
    return root / "data" / "cache"


def ticker_to_fund_symbol(ticker: str) -> str:
    return ticker.split(".")[0]


def normalize_stock_code(value: Any) -> str:
    text = str(value).strip()
    if not text or text.lower() == "nan":
        return ""
    if "." in text:
        text = text.split(".")[0]
    return text.zfill(6)


def _pick_column(frame: Any, candidates: tuple[str, ...]) -> str | None:
    for name in candidates:
        if name in frame.columns:
            return name
    return None


def _normalize_holdings_columns(frame: Any) -> Any:
    rename_map: dict[str, str] = {}
    for column in frame.columns:
        cleaned = re.sub(r"\s+", "", str(column))
        if cleaned in {"占净值比例", "占净值比例(%)"}:
            rename_map[column] = "weight_pct"
        elif cleaned in {"股票代码", "证券代码"}:
            rename_map[column] = "stock_code"
        elif cleaned in {"股票名称", "证券名称"}:
            rename_map[column] = "name"
        elif cleaned in {"季度", "报告期"}:
            rename_map[column] = "report_period"
    if rename_map:
        frame = frame.rename(columns=rename_map)
    return frame


def _parse_weight(value: Any) -> float | None:
    if value is None or value == "":
        return None
    text = str(value).strip().replace("%", "").replace(",", "")
    if not text:
        return None
    try:
        return round(float(text), 2)
    except ValueError:
        return None


def fetch_etf_top_holdings(
    symbol: str,
    top_n: int = 10,
    ak: Any | None = None,
) -> dict[str, Any]:
    if ak is None:
        import akshare as ak_module

        ak = ak_module

    current_year = date.today().year
    years = [str(current_year), str(current_year - 1)]
    last_error: str | None = None

    for year in years:
        try:
            frame = ak.fund_portfolio_hold_em(symbol=symbol, date=year)
        except Exception as exc:  # noqa: BLE001
            last_error = str(exc)
            continue

        if frame is None or frame.empty:
            last_error = "empty holdings"
            continue

        frame = _normalize_holdings_columns(frame)
        period_col = _pick_column(frame, ("report_period",))
        weight_col = _pick_column(frame, ("weight_pct",))
        code_col = _pick_column(frame, ("stock_code",))
        name_col = _pick_column(frame, ("name",))

        if not all([period_col, weight_col, code_col, name_col]):
            last_error = "missing expected holdings columns"
            continue

        latest_period = frame[period_col].iloc[0]
        latest = frame[frame[period_col] == latest_period].copy()
        latest["_weight"] = latest[weight_col].map(_parse_weight)
        latest = latest[latest["_weight"].notna()]
        latest = latest.sort_values("_weight", ascending=False).head(top_n)

        holdings: list[dict[str, Any]] = []
        for _, row in latest.iterrows():
            stock_code = normalize_stock_code(row[code_col])
            if not stock_code:
                continue
            holdings.append(
                {
                    "stock_code": stock_code,
                    "name": str(row[name_col]).strip(),
                    "weight_pct": float(row["_weight"]),
                }
            )

        if holdings:
            return {
                "top_holdings": holdings,
                "holdings_as_of": str(latest_period),
                "holdings_source": "akshare:fund_portfolio_hold_em",
                "holdings_error": None,
            }

        last_error = "no stock holdings in latest period"

    return {
        "top_holdings": [],
        "holdings_as_of": None,
        "holdings_source": "akshare:fund_portfolio_hold_em",
        "holdings_error": last_error or "no holdings data",
    }


def _cache_is_fresh(cache_path: Path, cache_days: int) -> bool:
    if not cache_path.is_file():
        return False
    mtime = datetime.fromtimestamp(cache_path.stat().st_mtime)
    return datetime.now() - mtime < timedelta(days=cache_days)


def _load_l2_to_l1(ak: Any) -> dict[str, str]:
    frame = ak.sw_index_second_info()
    mapping: dict[str, str] = {}
    for _, row in frame.iterrows():
        l2_name = str(row.get("行业名称", "")).strip()
        l1_name = str(row.get("上级行业", "")).strip()
        if l2_name and l1_name:
            mapping[l2_name] = l1_name
    return mapping


def build_sw_industry_map(ak: Any, log_fn: Any = print) -> dict[str, dict[str, str]]:
    l2_to_l1 = _load_l2_to_l1(ak)
    third_frame = ak.sw_index_third_info()
    stock_map: dict[str, dict[str, str]] = {}

    for index, row in third_frame.iterrows():
        l3_code = str(row.get("行业代码", "")).replace(".SI", "").strip()
        l2_name = str(row.get("上级行业", "")).strip()
        if not l3_code or not l2_name:
            continue
        l1_name = l2_to_l1.get(l2_name, "—")

        try:
            cons = ak.index_component_sw(symbol=l3_code)
        except Exception as exc:  # noqa: BLE001
            log_fn(f"Warning: index_component_sw failed for {l3_code}: {exc}")
            continue

        code_col = _pick_column(cons, ("证券代码", "股票代码"))
        if code_col is None:
            continue

        for raw_code in cons[code_col]:
            stock_code = normalize_stock_code(raw_code)
            if stock_code:
                stock_map[stock_code] = {"l1": l1_name, "l2": l2_name}

        if index + 1 < len(third_frame):
            time.sleep(AKSHARE_REQUEST_INTERVAL)

    return stock_map


def load_sw_industry_map(
    cache_days: int = 7,
    force_refresh: bool = False,
    workspace_root: Path | None = None,
    log_fn: Any = print,
) -> dict[str, dict[str, str]]:
    cache_dir = resolve_cache_dir(workspace_root)
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path = cache_dir / CACHE_FILENAME

    if not force_refresh and _cache_is_fresh(cache_path, cache_days):
        try:
            payload = json.loads(cache_path.read_text(encoding="utf-8"))
            stocks = payload.get("stocks")
            if isinstance(stocks, dict) and stocks:
                return stocks
        except (json.JSONDecodeError, OSError) as exc:
            log_fn(f"Warning: invalid industry cache, rebuilding: {exc}")

    import akshare as ak

    log_fn("Building Shenwan industry map (first run may take ~2 minutes)...")
    stock_map = build_sw_industry_map(ak, log_fn=log_fn)
    cache_path.write_text(
        json.dumps(
            {
                "built_at": datetime.now().isoformat(timespec="seconds"),
                "stock_count": len(stock_map),
                "stocks": stock_map,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return stock_map


def enrich_holdings_with_industry(
    holdings: list[dict[str, Any]],
    industry_map: dict[str, dict[str, str]],
) -> list[dict[str, Any]]:
    enriched: list[dict[str, Any]] = []
    for item in holdings:
        stock_code = normalize_stock_code(item.get("stock_code", ""))
        industries = industry_map.get(stock_code, {})
        enriched.append(
            {
                **item,
                "industry_l1": industries.get("l1") or "—",
                "industry_l2": industries.get("l2") or "—",
            }
        )
    return enriched
