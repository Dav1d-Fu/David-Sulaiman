#!/usr/bin/env python3
"""将 notes/{topic}/expert-pdf 下的 PDF 转为 Markdown（Marker，幂等）。"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from kb_utils import build_frontmatter, infer_report_date
from workspace_paths import (
    find_workspace_root,
    resolve_config_dir,
    resolve_config_path,
    resolve_expert_md_dir,
    resolve_expert_pdf_dir,
    resolve_marker_tmp_dir,
)


def configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if stream and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def load_pdf_config(workspace_root: Path) -> dict[str, Any]:
    config_path = resolve_config_path(resolve_config_dir(workspace_root))
    if not config_path.is_file():
        return {}
    with config_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    return data.get("pdf") or {}


def _read_marker_cli_output(output_dir: Path, stem: str) -> str:
    candidates = [
        output_dir / stem / f"{stem}.md",
        output_dir / f"{stem}.md",
    ]
    for path in candidates:
        if path.is_file():
            return path.read_text(encoding="utf-8").strip()
    nested = list(output_dir.rglob("*.md"))
    if nested:
        return nested[0].read_text(encoding="utf-8").strip()
    raise FileNotFoundError(f"Marker output not found under {output_dir}")


def run_marker_api(pdf_path: Path, pdf_config: dict[str, Any]) -> str:
    from marker.converters.pdf import PdfConverter
    from marker.models import create_model_dict
    from marker.output import text_from_rendered

    config_dict: dict[str, Any] = {"output_format": "markdown"}
    if pdf_config.get("disable_image_extraction", True):
        config_dict["disable_image_extraction"] = True
    if pdf_config.get("use_llm"):
        config_dict["use_llm"] = True

    from marker.config.parser import ConfigParser

    config_parser = ConfigParser(config_dict)
    converter = PdfConverter(
        config=config_parser.generate_config_dict(),
        artifact_dict=create_model_dict(),
        processor_list=config_parser.get_processors(),
        renderer=config_parser.get_renderer(),
        llm_service=config_parser.get_llm_service(),
    )

    rendered = converter(str(pdf_path))
    body, _, _ = text_from_rendered(rendered)
    return (body or "").strip()


def run_marker_cli(
    pdf_path: Path,
    output_dir: Path,
    pdf_config: dict[str, Any],
) -> str:
    output_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        "marker_single",
        str(pdf_path),
        "--output_dir",
        str(output_dir),
    ]
    if pdf_config.get("disable_image_extraction", True):
        cmd.append("--disable_image_extraction")
    if pdf_config.get("use_llm"):
        cmd.append("--use_llm")

    subprocess.run(cmd, check=True, capture_output=True, text=True)
    return _read_marker_cli_output(output_dir, pdf_path.stem)


def run_marker(
    pdf_path: Path,
    tmp_dir: Path,
    pdf_config: dict[str, Any],
) -> str:
    per_pdf_tmp = tmp_dir / pdf_path.stem
    if per_pdf_tmp.exists():
        shutil.rmtree(per_pdf_tmp, ignore_errors=True)

    try:
        return run_marker_api(pdf_path, pdf_config)
    except Exception as api_exc:  # noqa: BLE001
        log(f"Marker API failed for {pdf_path.name}, falling back to CLI: {api_exc}")
        return run_marker_cli(pdf_path, per_pdf_tmp, pdf_config)


def convert_pdf(
    pdf_path: Path,
    md_path: Path,
    topic: str,
    workspace_root: Path,
    pdf_config: dict[str, Any],
    tmp_dir: Path,
) -> dict[str, Any]:
    body = run_marker(pdf_path, tmp_dir, pdf_config)
    rel_pdf = pdf_path.relative_to(workspace_root).as_posix()
    report_date = infer_report_date(pdf_path)
    meta: dict[str, Any] = {
        "source_type": "expert",
        "source_ref": rel_pdf,
        "source_title": pdf_path.stem,
        "created_at": date.today().isoformat(),
        "topic": topic,
        "converter": "marker",
    }
    if report_date:
        meta["report_date"] = report_date

    frontmatter = build_frontmatter(meta)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text(frontmatter + body + "\n", encoding="utf-8")
    return {
        "pdf": str(pdf_path),
        "md": str(md_path),
        "status": "converted",
        "chars": len(body),
        "converter": "marker",
    }


def convert_topic(
    workspace_root: Path,
    topic: str,
    force: bool = False,
    pdf_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if pdf_config is None:
        pdf_config = load_pdf_config(workspace_root)

    pdf_dir = resolve_expert_pdf_dir(workspace_root, topic)
    md_dir = resolve_expert_md_dir(workspace_root, topic)
    tmp_dir = resolve_marker_tmp_dir(workspace_root, topic)
    results: list[dict[str, Any]] = []

    if not pdf_dir.is_dir():
        return {"topic": topic, "converted": [], "skipped": [], "errors": ["expert-pdf dir missing"]}

    pdfs = sorted(pdf_dir.glob("*.pdf"))
    if not pdfs:
        return {"topic": topic, "converted": [], "skipped": [], "errors": []}

    for pdf_path in pdfs:
        md_path = md_dir / f"{pdf_path.stem}.md"
        if (
            not force
            and md_path.is_file()
            and md_path.stat().st_mtime >= pdf_path.stat().st_mtime
        ):
            results.append({"pdf": str(pdf_path), "md": str(md_path), "status": "skipped"})
            continue
        try:
            results.append(
                convert_pdf(pdf_path, md_path, topic, workspace_root, pdf_config, tmp_dir)
            )
        except Exception as exc:  # noqa: BLE001
            log(f"Warning: failed to convert {pdf_path.name}: {exc}")
            results.append({"pdf": str(pdf_path), "status": "error", "error": str(exc)})

    converted = [row for row in results if row.get("status") == "converted"]
    skipped = [row for row in results if row.get("status") == "skipped"]
    errors = [row for row in results if row.get("status") == "error"]
    return {"topic": topic, "converted": converted, "skipped": skipped, "errors": errors}


def main() -> int:
    configure_stdio()
    parser = argparse.ArgumentParser(description="Convert expert-pdf to expert-md (Marker)")
    parser.add_argument("--topic", required=True, help="Research topic slug, e.g. copper")
    parser.add_argument("--force", action="store_true", help="Re-convert even if up to date")
    args = parser.parse_args()

    root = find_workspace_root(Path(__file__).resolve().parent)
    payload = convert_topic(root, args.topic, force=args.force)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if not payload.get("errors") else 1


if __name__ == "__main__":
    raise SystemExit(main())
