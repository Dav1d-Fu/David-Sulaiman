#!/usr/bin/env python3
"""扫描 notes/{topic} 下 expert-md / expert / self，生成 kb-manifest-{topic}.json。"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from kb_utils import infer_report_date, make_manifest_entry, write_manifest
from workspace_paths import (
    find_workspace_root,
    resolve_config_dir,
    resolve_config_path,
    resolve_expert_md_dir,
    resolve_expert_notes_dir,
    resolve_manifest_path,
    resolve_self_notes_dir,
)

SUGGESTED_READING_NOTES = (
    "latest-first for synthesis; use expert_timeline (ascending) for narrative evolution"
)


def configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if stream and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def collect_entries(workspace_root: Path, topic: str) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []

    md_dir = resolve_expert_md_dir(workspace_root, topic)
    if md_dir.is_dir():
        for path in sorted(md_dir.glob("*.md")):
            rel_pdf_guess = f"notes/{topic}/expert-pdf/{path.stem}.pdf"
            entries.append(
                make_manifest_entry(path, workspace_root, "expert", rel_pdf_guess)
            )

    for subdir, source_type, resolver in (
        ("expert", "expert", resolve_expert_notes_dir),
        ("self", "self", resolve_self_notes_dir),
    ):
        dir_path = resolver(workspace_root, topic)
        if not dir_path.is_dir():
            continue
        for path in sorted(dir_path.glob("*.md")):
            entries.append(make_manifest_entry(path, workspace_root, source_type))

    entries.sort(key=lambda item: item.get("mtime", ""), reverse=True)
    return entries


def _is_expert_md(entry: dict[str, Any]) -> bool:
    return "/expert-md/" in entry.get("path", "")


def _sort_key_report_date(entry: dict[str, Any]) -> tuple[int, str]:
    report_date = entry.get("report_date")
    if report_date:
        return (0, report_date)
    return (1, entry.get("mtime", ""))


def build_expert_timeline(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    expert_md = [e for e in entries if _is_expert_md(e)]
    expert_md.sort(key=_sort_key_report_date)
    timeline: list[dict[str, Any]] = []
    for entry in expert_md:
        timeline.append(
            {
                "report_date": entry.get("report_date") or "unknown",
                "path": entry["path"],
                "filename": entry["filename"],
                "source_title": entry.get("source_title", entry["filename"]),
            }
        )
    return timeline


def find_latest_expert_md(entries: list[dict[str, Any]]) -> str | None:
    dated = [e for e in entries if _is_expert_md(e) and e.get("report_date")]
    if not dated:
        undated = [e for e in entries if _is_expert_md(e)]
        return undated[0]["path"] if undated else None
    dated.sort(key=lambda e: e["report_date"], reverse=True)
    return dated[0]["path"]


def suggest_reading_list(
    entries: list[dict[str, Any]],
    max_expert_md: int,
    prefer_notes_first: bool,
    max_self: int = 2,
    latest_expert_md: str | None = None,
) -> list[str]:
    self_notes = [
        e["path"]
        for e in entries
        if e["source_type"] == "self" and "/self/" in e["path"]
    ][:max_self]

    expert_notes = [
        e["path"]
        for e in entries
        if e["source_type"] == "expert" and "/expert/" in e["path"] and "/expert-md/" not in e["path"]
    ]

    expert_md_entries = [e for e in entries if _is_expert_md(e)]
    expert_md_entries.sort(key=_sort_key_report_date, reverse=True)

    ordered_md: list[str] = []
    if latest_expert_md:
        ordered_md.append(latest_expert_md)
    for entry in expert_md_entries:
        path = entry["path"]
        if path not in ordered_md:
            ordered_md.append(path)
    expert_md = ordered_md[:max_expert_md]

    if prefer_notes_first:
        return self_notes + expert_md + expert_notes
    return expert_md + expert_notes + self_notes


def build_manifest(
    workspace_root: Path,
    topic: str,
    max_expert_md: int | None = None,
) -> dict[str, Any]:
    config = load_yaml(resolve_config_path(resolve_config_dir(workspace_root)))
    kb_cfg = config.get("kb") or {}
    if max_expert_md is None:
        max_expert_md = int(
            kb_cfg.get("max_expert_md_files", kb_cfg.get("max_converted_files", 10))
        )
    prefer_notes = bool(kb_cfg.get("prefer_notes_first", True))
    max_self = int(kb_cfg.get("max_self_notes", 2))

    entries = collect_entries(workspace_root, topic)
    expert_timeline = build_expert_timeline(entries)
    latest_expert_md = find_latest_expert_md(entries)

    payload = {
        "topic": topic,
        "built_at": datetime.now().isoformat(timespec="seconds"),
        "entry_count": len(entries),
        "entries": entries,
        "expert_timeline": expert_timeline,
        "latest_expert_md": latest_expert_md,
        "suggested_reading_notes": SUGGESTED_READING_NOTES,
        "suggested_reading": suggest_reading_list(
            entries,
            max_expert_md,
            prefer_notes,
            max_self=max_self,
            latest_expert_md=latest_expert_md,
        ),
    }

    manifest_path = resolve_manifest_path(workspace_root, topic)
    write_manifest(manifest_path, payload)
    payload["manifest_path"] = str(manifest_path)
    return payload


def main() -> int:
    configure_stdio()
    parser = argparse.ArgumentParser(description="Build knowledge base manifest")
    parser.add_argument("--topic", required=True)
    parser.add_argument("--max-files", type=int, default=None)
    args = parser.parse_args()

    root = find_workspace_root(Path(__file__).resolve().parent)
    payload = build_manifest(root, args.topic, max_expert_md=args.max_files)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
