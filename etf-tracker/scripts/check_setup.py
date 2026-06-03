#!/usr/bin/env python3
"""ETF Tracker 环境检查。"""

from __future__ import annotations

import os
import sys
from io import StringIO
from pathlib import Path

from workspace_paths import (
    find_workspace_root,
    resolve_config_dir,
    resolve_config_path,
    resolve_env_path,
    resolve_pool_path,
    resolve_reports_dir,
    resolve_template_path,
)

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

OK = "[OK]"
FAIL = "[FAIL]"
WARN = "[WARN]"


def check(name: str, passed: bool, msg: str = "") -> bool:
    status = OK if passed else FAIL
    detail = f" - {msg}" if msg else ""
    print(f"  {status} {name}{detail}")
    return passed


def warn(name: str, msg: str = "") -> None:
    detail = f" - {msg}" if msg else ""
    print(f"  {WARN} {name}{detail}")


def env_flag(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name, "").strip().lower()
    if not raw:
        return default
    return raw in {"1", "true", "yes", "on"}


def load_env_file(env_path: Path) -> None:
    from dotenv import dotenv_values

    raw_text = env_path.read_text(encoding="utf-8-sig")
    parsed = dotenv_values(stream=StringIO(raw_text))
    for key, value in parsed.items():
        if value is not None and key not in os.environ:
            os.environ[key] = value


def main() -> int:
    print("ETF Tracker 环境检查\n")
    root = find_workspace_root(Path(__file__).resolve().parent)
    config_dir = resolve_config_dir(root)
    all_ok = True

    all_ok &= check("Python >= 3.10", sys.version_info >= (3, 10))

    for pkg, mod in (("requests", "requests"), ("dotenv", "dotenv"), ("yaml", "yaml")):
        try:
            __import__(mod)
            check(f"依赖包 {pkg}", True)
        except ImportError:
            all_ok &= check(f"依赖包 {pkg}", False)

    all_ok &= check("config/etf-tracker.yaml", resolve_config_path(config_dir).is_file())
    all_ok &= check("config/etf-tracker-pool.md", resolve_pool_path(config_dir).is_file())
    all_ok &= check("config/etf-tracker-research.rules.md", (config_dir / "etf-tracker-research.rules.md").is_file())
    all_ok &= check("config/etf-tracker-writing.rules.md", (config_dir / "etf-tracker-writing.rules.md").is_file())
    all_ok &= check("config/etf-tracker-weekly.rules.md", (config_dir / "etf-tracker-weekly.rules.md").is_file())
    all_ok &= check("templates/ 周报模板", (root / "templates" / "etf-tracker-report-template.md").is_file())
    all_ok &= check("templates/ 点评模板", resolve_template_path(root).parent.joinpath("etf-tracker-commentary-template.md").is_file())
    all_ok &= check("scripts/fetch_etf_data.py", (root / "scripts" / "fetch_etf_data.py").is_file())
    all_ok &= check("scripts/generate_weekly_report.py", (root / "scripts" / "generate_weekly_report.py").is_file())
    all_ok &= check("etf-tracker-reports/", resolve_reports_dir(root).is_dir())

    env_path = resolve_env_path(config_dir)
    if env_path.is_file():
        load_env_file(env_path)
        check("config/etf-tracker.env", True)
    else:
        warn("config/etf-tracker.env", "请 cp etf-tracker.env.example etf-tracker.env")

    if env_flag("ENABLE_AKSHARE", default=True):
        try:
            import akshare as ak  # type: ignore
            from fetch_etf_data import parse_pool, ticker_to_sina_symbol
            from fetch_etf_holdings import fetch_etf_top_holdings, load_sw_industry_map

            pool = parse_pool(resolve_pool_path(config_dir))
            if pool:
                first = pool[0]["ticker"]
                sina = ticker_to_sina_symbol(first)
                frame = ak.fund_etf_hist_sina(symbol=sina)
                ok = frame is not None and not frame.empty
                all_ok &= check(
                    "AKShare 新浪接口",
                    ok,
                    f"{first} → {sina}，{len(frame) if ok else 0} 行",
                )

                fund_symbol = first.split(".")[0]
                holdings = fetch_etf_top_holdings(fund_symbol, top_n=3, ak=ak)
                hold_ok = bool(holdings.get("top_holdings"))
                all_ok &= check(
                    "AKShare 持仓接口",
                    hold_ok,
                    f"{fund_symbol}，{len(holdings.get('top_holdings') or [])} 条",
                )

                industry_map = load_sw_industry_map(
                    cache_days=7,
                    workspace_root=root,
                    log_fn=lambda _msg: None,
                )
                all_ok &= check(
                    "申万行业映射",
                    bool(industry_map),
                    f"{len(industry_map)} 只股票",
                )
            else:
                warn("AKShare 新浪接口", "ETF 池为空，跳过")
        except ImportError:
            all_ok &= check("AKShare", False, "pip install akshare")
        except Exception as exc:  # noqa: BLE001
            all_ok &= check("AKShare 接口", False, str(exc))
    else:
        warn("ENABLE_AKSHARE", "已关闭，行情将不可用")

    if env_flag("ENABLE_TUSHARE", default=False):
        token = os.environ.get("TUSHARE_TOKEN", "").strip()
        if token:
            try:
                import tushare as ts  # type: ignore

                client = ts.pro_api(token)
                client.trade_cal(exchange="SSE", start_date="20260101", end_date="20260102")
                check("TUSHARE_TOKEN（可选回退）", True)
            except Exception as exc:  # noqa: BLE001
                warn("TUSHARE_TOKEN", str(exc))
        else:
            warn("TUSHARE_TOKEN", "ENABLE_TUSHARE=1 但未设置 token")

    print()
    if all_ok:
        print("检查通过。可运行 /etf-weekly 与 /etf-commentary。")
        return 0
    print("部分检查未通过。")
    return 1


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    raise SystemExit(main())
