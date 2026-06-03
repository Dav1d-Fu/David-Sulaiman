#!/usr/bin/env python3
"""生成 ETF 周度追踪报告。"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from fetch_etf_data import fetch_all
from workspace_paths import (
    find_workspace_root,
    resolve_config_dir,
    resolve_config_path,
    resolve_reports_dir,
    resolve_template_path,
)

WEEKDAY_CN = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]


def configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if stream and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def format_pct(value: Any) -> str:
    if value is None:
        return "N/A"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "N/A"
    sign = "+" if number > 0 else ""
    return f"{sign}{number:.2f}%"


def format_period(start: str, end: str) -> str:
    def fmt(raw: str) -> str:
        if len(raw) == 8:
            return f"{raw[:4]}-{raw[4:6]}-{raw[6:8]}"
        return raw

    return f"{fmt(start)} ~ {fmt(end)}"


def build_holdings_table(holdings: list[dict[str, Any]], error: str | None) -> str:
    if error and not holdings:
        return f"暂无股票持仓数据（{error}）"

    if not holdings:
        return "暂无股票持仓数据"

    lines = [
        "| 序号 | 持仓名称 | 仓位占比 | 一级行业 | 二级行业 |",
        "|------|----------|----------|----------|----------|",
    ]
    for index, row in enumerate(holdings, start=1):
        weight = row.get("weight_pct")
        weight_text = f"{float(weight):.2f}%" if weight is not None else "—"
        lines.append(
            f"| {index} | {row.get('name', '—')} | {weight_text} | "
            f"{row.get('industry_l1', '—')} | {row.get('industry_l2', '—')} |"
        )
    return "\n".join(lines)


def build_etf_sections(etfs: list[dict[str, Any]]) -> str:
    rows = [row for row in etfs if row.get("weekly_change_pct") is not None]
    rows.sort(key=lambda row: float(row["weekly_change_pct"]), reverse=True)

    if not rows:
        return "- 未能获取有效 ETF 行情数据。"

    blocks: list[str] = []
    for row in rows:
        title = (
            f"## {row['name']}（{row['display_code']}） · "
            f"近一周 {format_pct(row['weekly_change_pct'])}"
        )
        as_of = row.get("holdings_as_of")
        subtitle = f"\n\n> 持仓报告期：{as_of}" if as_of else ""
        table = build_holdings_table(
            row.get("top_holdings") or [],
            row.get("holdings_error"),
        )
        blocks.append(f"{title}{subtitle}\n\n{table}")

    return "\n\n".join(blocks)


def render_template(template: str, mapping: dict[str, str]) -> str:
    content = template
    for key, value in mapping.items():
        content = content.replace("{" + key + "}", value)
    return content


def main() -> int:
    configure_stdio()
    root = find_workspace_root(Path(__file__).resolve().parent)
    config_dir = resolve_config_dir(root)
    config = load_yaml(resolve_config_path(config_dir))
    tracking = config.get("tracking") or {}
    lookback = int(tracking.get("lookback_days", 5))

    payload = fetch_all(config_dir, lookback=lookback)
    etfs = payload.get("etfs", [])
    period_start_fmt = (
        format_period(payload.get("period_start", ""), "").split(" ~ ")[0]
        if payload.get("period_start")
        else ""
    )
    period_end_fmt = (
        format_period("", payload.get("period_end", "")).split(" ~ ")[-1]
        if payload.get("period_end")
        else ""
    )

    today = date.today()
    weekday = WEEKDAY_CN[today.weekday()]
    template_path = resolve_template_path(root)
    template = template_path.read_text(encoding="utf-8")

    report = render_template(
        template,
        {
            "DATE": today.isoformat(),
            "WEEKDAY": weekday,
            "PERIOD_START": period_start_fmt or payload.get("period_start", ""),
            "PERIOD_END": period_end_fmt or payload.get("period_end", ""),
            "LOOKBACK_DAYS": str(lookback),
            "ETF_SECTIONS": build_etf_sections(etfs),
        },
    )

    report_dir = resolve_reports_dir(root) / today.strftime("%Y-%m")
    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_dir / f"weekly-{today.isoformat()}.md"
    report_path.write_text(report, encoding="utf-8")

    print(json.dumps({"report_path": str(report_path)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
