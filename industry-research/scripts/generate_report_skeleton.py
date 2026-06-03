#!/usr/bin/env python3
"""生成行业研究初稿骨架（含知识库阅读清单与章节索引）。"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

from build_kb_manifest import build_manifest
from workspace_paths import find_workspace_root, resolve_reports_dir


def configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if stream and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def _sections_preview(entry: dict[str, Any], limit: int = 4) -> str:
    sections = entry.get("sections") or []
    if not sections:
        return "—"
    return "; ".join(
        f"「{s['title']}」L{s['line_start']}-{s['line_end']}" for s in sections[:limit]
    )


def build_kb_reading_section(manifest: dict[str, Any]) -> str:
    entry_map = {e["path"]: e for e in manifest.get("entries", [])}
    latest = manifest.get("latest_expert_md")
    latest_name = entry_map.get(latest, {}).get("filename", Path(latest or "").name)

    lines = [
        "## 知识库阅读清单（Agent 内部，成稿前删除本节）",
        "",
        f"> **定调必读**：`{latest_name}`（`latest_expert_md`）— 核心观点 ≥50% bullets 须引用此文件",
        "",
        "### 专家报告时序（旧→新，供「观点演进」）",
        "",
        "| 日期 | 文件 | 章节预览 |",
        "|------|------|----------|",
    ]
    for item in manifest.get("expert_timeline", []):
        entry = entry_map.get(item["path"], {})
        report_date = item.get("report_date", "unknown")
        if report_date == "unknown":
            report_date = "日期未知"
        lines.append(
            f"| {report_date} | `{item.get('filename', Path(item['path']).name)}` | {_sections_preview(entry)} |"
        )

    lines.extend(
        [
            "",
            "### 阅读优先级（suggested_reading）",
            "",
            "| 文件 | 类型 | 备注 |",
            "|------|------|------|",
        ]
    )
    for path in manifest.get("suggested_reading", []):
        entry = entry_map.get(path, {})
        note = "定调必读" if path == latest else ""
        lines.append(
            f"| `{entry.get('filename', Path(path).name)}` | {entry.get('source_type', '—')} | {note} |"
        )

    lines.extend(
        [
            "",
            "> 正文引用格式：`〔KB: {filename} §「{章节}」L{start}-L{end}〕`",
            "",
        ]
    )
    return "\n".join(lines)


def build_skeleton_body(topic: str, today: str, manifest: dict[str, Any]) -> str:
    kb_section = build_kb_reading_section(manifest)
    latest = manifest.get("latest_expert_md", "")
    latest_file = Path(latest).name if latest else "（见 manifest latest_expert_md）"

    return f"""# {topic} 行业研究 — {today}

> 研究主题：{topic} | 初稿 | {today}

{kb_section}

## 核心观点

<!-- TODO: Agent 替换 — 5–7 条 bullet；≥50% 须引用 latest_expert_md（{latest_file}）；旧报告仅作背景 -->

- （待补充）

## 观点演进

<!-- TODO: Agent 替换 — 按 expert_timeline 从旧到新；每阶段 1 段 ≥80 字，须 inline KB 引用 -->

（待补充：按 report_date 升序复盘专家观点如何演变）

## 供需分析

<!-- TODO: Agent 替换 — 表格 ≥4 行 + 各维度展开论述；以最新观点为基准 -->

| 维度 | 供给 | 需求 | 缺口/平衡 |
|------|------|------|-----------|
| （待补充） | | | |

（待补充：按维度展开，每段 ≥80 字）

## 估值测算

> 数据截至：（待补充）

<!-- TODO: Agent 替换 — 指标表 + 情景假设 2–3 段 -->

| 指标 | 数值/区间 | 来源与时间 |
|------|-----------|------------|
| （待补充） | | |

（待补充：情景假设）

## 推荐标的

<!-- TODO: Agent 替换 — 表格 ≥3 行 -->

| 标的 | 逻辑 | 风险点 |
|------|------|--------|
| （待补充） | | |

## 风险监控

<!-- TODO: Agent 替换 — ≥6 条 -->

- （待补充）

## 参考资料

### 知识库

<!-- TODO: 每条含 filename + §章节 + L行号 -->

- （待补充）

### 互联网搜索

<!-- TODO: Step 5 检索结果 -->

- （待补充）
"""


def main() -> int:
    configure_stdio()
    parser = argparse.ArgumentParser(description="Generate industry research report skeleton")
    parser.add_argument("--topic", required=True)
    args = parser.parse_args()

    root = find_workspace_root(Path(__file__).resolve().parent)
    manifest = build_manifest(root, args.topic)

    today = date.today().isoformat()
    report_dir = resolve_reports_dir(root) / today[:7]
    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_dir / f"{args.topic}-{today}.md"
    report_path.write_text(build_skeleton_body(args.topic, today, manifest), encoding="utf-8")

    section_outlines = {
        e["path"]: e.get("sections", [])[:12]
        for e in manifest.get("entries", [])
        if e["path"] in manifest.get("suggested_reading", [])
    }

    payload = {
        "report_path": str(report_path),
        "topic": args.topic,
        "kb_files": manifest.get("suggested_reading", []),
        "expert_timeline": manifest.get("expert_timeline", []),
        "latest_expert_md": manifest.get("latest_expert_md"),
        "section_outlines": section_outlines,
        "manifest_path": manifest.get("manifest_path"),
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
