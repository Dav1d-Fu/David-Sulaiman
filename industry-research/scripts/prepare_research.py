#!/usr/bin/env python3
"""一键准备研究：PDF 转换 + manifest 构建。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from build_kb_manifest import build_manifest
from convert_pdfs import convert_topic
from workspace_paths import find_workspace_root


def configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if stream and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def main() -> int:
    configure_stdio()
    parser = argparse.ArgumentParser(description="Prepare industry research knowledge base")
    parser.add_argument("--topic", required=True)
    parser.add_argument("--max-files", type=int, default=None)
    parser.add_argument("--force-convert", action="store_true")
    args = parser.parse_args()

    root = find_workspace_root(Path(__file__).resolve().parent)
    convert_result = convert_topic(root, args.topic, force=args.force_convert)
    manifest = build_manifest(root, args.topic, max_expert_md=args.max_files)

    payload = {
        "topic": args.topic,
        "convert": convert_result,
        "manifest_path": manifest["manifest_path"],
        "entry_count": manifest["entry_count"],
        "suggested_reading": manifest["suggested_reading"],
        "entries": manifest["entries"],
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
