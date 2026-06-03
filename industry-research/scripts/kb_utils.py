#!/usr/bin/env python3
"""知识库 frontmatter 与 manifest 共用工具。"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)
HEADING_RE = re.compile(r"^(#{1,3})\s+(.+?)\s*$")
PSEUDO_SECTION_RE = re.compile(
    r"^[\s]*([\u4e00-\u9fffA-Za-z0-9：:（）\-\s]{2,24})[\s]*$"
)
REPORT_DATE_RE = re.compile(r"^(\d{4})\.(\d{2})\.(\d{2})\.")


def infer_report_date(path: Path) -> str | None:
    """从文件名前缀 YYYY.MM.DD 解析，返回 ISO date。"""
    match = REPORT_DATE_RE.match(path.stem)
    if not match:
        return None
    year, month, day = match.groups()
    return f"{year}-{month}-{day}"


def parse_simple_yaml_block(text: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        result[key.strip()] = value.strip().strip('"').strip("'")
    return result


def parse_frontmatter(content: str) -> tuple[dict[str, str], str]:
    match = FRONTMATTER_RE.match(content)
    if not match:
        return {}, content
    meta = parse_simple_yaml_block(match.group(1))
    body = content[match.end() :]
    return meta, body


def build_frontmatter(meta: dict[str, Any]) -> str:
    lines = ["---"]
    for key, value in meta.items():
        lines.append(f"{key}: {value}")
    lines.append("---")
    lines.append("")
    return "\n".join(lines)


def read_text_meta(path: Path) -> dict[str, str]:
    try:
        content = path.read_text(encoding="utf-8")
    except OSError:
        return {}
    meta, _ = parse_frontmatter(content)
    return meta


def file_mtime_iso(path: Path) -> str:
    return datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds")


def infer_title(path: Path, meta: dict[str, str]) -> str:
    if meta.get("source_title"):
        return meta["source_title"]
    return path.stem


def _is_pseudo_section(line: str) -> str | None:
    stripped = line.strip()
    if not stripped or stripped.startswith("|") or stripped.startswith("---"):
        return None
    if "http" in stripped or "@" in stripped or "SAC" in stripped:
        return None
    if re.fullmatch(r"[\d\s\.\-\+%]+", stripped):
        return None
    match = PSEUDO_SECTION_RE.match(stripped)
    if not match:
        return None
    title = match.group(1).strip()
    if len(title) < 2 or len(title) > 24:
        return None
    if title in {"有色金属", "证券研究报告"}:
        return title
    cjk = sum(1 for ch in title if "\u4e00" <= ch <= "\u9fff")
    if cjk >= 2:
        return title
    return None


def extract_md_outline(path: Path, max_sections: int = 40) -> list[dict[str, Any]]:
    try:
        content = path.read_text(encoding="utf-8")
    except OSError:
        return []

    _, body = parse_frontmatter(content)
    lines = body.splitlines()
    headings: list[tuple[int, int, str]] = []

    for index, line in enumerate(lines, start=1):
        match = HEADING_RE.match(line.strip())
        if match:
            headings.append((index, len(match.group(1)), match.group(2).strip()))
            continue
        pseudo = _is_pseudo_section(line)
        if pseudo and pseudo not in {h[2] for h in headings}:
            headings.append((index, 2, pseudo))

    if not headings:
        return []

    outline: list[dict[str, Any]] = []
    for idx, (line_start, level, title) in enumerate(headings[:max_sections]):
        if idx + 1 < len(headings):
            line_end = headings[idx + 1][0] - 1
        else:
            line_end = min(line_start + 80, len(lines))
        outline.append(
            {
                "title": title,
                "level": level,
                "line_start": line_start,
                "line_end": line_end,
            }
        )
    return outline


def make_manifest_entry(
    path: Path,
    workspace_root: Path,
    source_type: str,
    default_ref: str | None = None,
) -> dict[str, Any]:
    meta = read_text_meta(path)
    rel = path.relative_to(workspace_root).as_posix()
    report_date = meta.get("report_date") or infer_report_date(path)
    entry: dict[str, Any] = {
        "path": rel,
        "filename": path.name,
        "source_type": meta.get("source_type") or source_type,
        "source_ref": meta.get("source_ref") or default_ref or rel,
        "source_title": infer_title(path, meta),
        "created_at": meta.get("created_at") or file_mtime_iso(path)[:10],
        "mtime": file_mtime_iso(path),
        "chars": path.stat().st_size,
        "sections": extract_md_outline(path),
    }
    if report_date:
        entry["report_date"] = report_date
    return entry


def write_manifest(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
