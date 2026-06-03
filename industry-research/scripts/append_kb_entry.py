#!/usr/bin/env python3
"""从研报初稿提取核心观点，追加到 notes/{topic}/self/。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

from kb_utils import build_frontmatter, parse_frontmatter
from workspace_paths import find_workspace_root, resolve_notes_dir


def configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if stream and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def extract_section(content: str, heading: str) -> str:
    pattern = re.compile(
        rf"^##\s*{re.escape(heading)}\s*$",
        re.MULTILINE,
    )
    match = pattern.search(content)
    if not match:
        return ""

    start = match.end()
    next_heading = re.search(r"^##\s+", content[start:], re.MULTILINE)
    end = start + next_heading.start() if next_heading else len(content)
    return content[start:end].strip()


def append_kb_entry(
    workspace_root: Path,
    topic: str,
    report_path: Path,
) -> dict[str, str]:
    if not report_path.is_file():
        raise FileNotFoundError(f"Report not found: {report_path}")

    content = report_path.read_text(encoding="utf-8")
    _, body = parse_frontmatter(content)
    core_views = extract_section(body if body else content, "核心观点")
    if not core_views:
        core_views = extract_section(content, "核心观点")
    if not core_views:
        raise ValueError("Report missing '## 核心观点' section")

    rel_report = report_path.relative_to(workspace_root).as_posix()
    today = date.today().isoformat()
    slug = report_path.stem
    out_dir = resolve_notes_dir(workspace_root, topic) / "self"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{today}-{slug}.md"

    note_body = (
        build_frontmatter(
            {
                "source_type": "self",
                "source_ref": rel_report,
                "source_title": f"研究初稿核心观点 — {slug}",
                "created_at": today,
                "topic": topic,
            }
        )
        + f"# 核心观点摘录\n\n{core_views}\n"
    )
    out_path.write_text(note_body, encoding="utf-8")

    return {
        "topic": topic,
        "report": rel_report,
        "note_path": out_path.relative_to(workspace_root).as_posix(),
    }


def main() -> int:
    configure_stdio()
    parser = argparse.ArgumentParser(description="Append self KB entry from report")
    parser.add_argument("--topic", required=True)
    parser.add_argument("--report", required=True, help="Path to report markdown")
    args = parser.parse_args()

    root = find_workspace_root(Path(__file__).resolve().parent)
    report_path = Path(args.report)
    if not report_path.is_absolute():
        report_path = root / report_path

    payload = append_kb_entry(root, args.topic, report_path)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
