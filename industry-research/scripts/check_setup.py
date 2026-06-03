#!/usr/bin/env python3
"""Industry Research 环境检查。"""

from __future__ import annotations

import sys
from pathlib import Path

from workspace_paths import (
    find_workspace_root,
    resolve_config_dir,
    resolve_config_path,
    resolve_expert_pdf_dir,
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


def main() -> int:
    print("Industry Research 环境检查\n")
    root = find_workspace_root(Path(__file__).resolve().parent)
    config_dir = resolve_config_dir(root)
    all_ok = True

    all_ok &= check("Python >= 3.10", sys.version_info >= (3, 10))
    all_ok &= check("config/industry-research.yaml", resolve_config_path(config_dir).is_file())
    all_ok &= check(
        "config/industry-research-research.rules.md",
        (config_dir / "industry-research-research.rules.md").is_file(),
    )
    all_ok &= check(
        "config/industry-research-writing.rules.md",
        (config_dir / "industry-research-writing.rules.md").is_file(),
    )
    all_ok &= check("templates/ 研报模板", resolve_template_path(root).is_file())
    all_ok &= check("notes/", (root / "notes").is_dir())
    all_ok &= check("scripts/convert_pdfs.py", (root / "scripts" / "convert_pdfs.py").is_file())
    all_ok &= check(
        "scripts/generate_report_skeleton.py",
        (root / "scripts" / "generate_report_skeleton.py").is_file(),
    )
    all_ok &= check(
        "scripts/prepare_research.py",
        (root / "scripts" / "prepare_research.py").is_file(),
    )

    try:
        from marker.converters.pdf import PdfConverter  # noqa: F401

        check("marker-pdf", True)
    except ImportError:
        all_ok &= check("marker-pdf", False, "pip install -r requirements-optional.txt")

    try:
        import torch

        if torch.backends.mps.is_available():
            warn("torch MPS", "macOS Apple Silicon 将使用 MPS 加速 Marker")
        elif torch.cuda.is_available():
            warn("torch CUDA", "将使用 CUDA 加速 Marker")
    except ImportError:
        warn("torch", "未安装；Marker 转换可能不可用")

    warn(
        "marker 许可证",
        "自用研究 OK；商业用途见 https://github.com/datalab-to/marker#commercial-usage",
    )

    try:
        import yaml  # noqa: F401

        check("pyyaml", True)
    except ImportError:
        all_ok &= check("pyyaml", False)

    notes_root = root / "notes"
    topics = [p.name for p in notes_root.iterdir() if p.is_dir()] if notes_root.is_dir() else []
    if topics:
        topic = "copper" if "copper" in topics else topics[0]
        pdf_dir = resolve_expert_pdf_dir(root, topic)
        pdfs = list(pdf_dir.glob("*.pdf")) if pdf_dir.is_dir() else []
        if pdfs:
            md_dir = pdf_dir.parent / "expert-md"
            needs_convert = any(
                not (md_dir / f"{pdf.stem}.md").is_file()
                or (md_dir / f"{pdf.stem}.md").stat().st_mtime < pdf.stat().st_mtime
                for pdf in pdfs
            )
            if needs_convert:
                warn(
                    "PDF 转换试跑",
                    f"{topic} 有未转换/过期 PDF，请运行: python convert_pdfs.py --topic {topic}",
                )
            else:
                try:
                    from convert_pdfs import convert_topic

                    result = convert_topic(root, topic)
                    converted = len(result.get("converted", []))
                    skipped = len(result.get("skipped", []))
                    check("PDF 转换试跑", True, f"{topic} converted={converted} skipped={skipped}")
                except Exception as exc:  # noqa: BLE001
                    all_ok &= check("PDF 转换试跑", False, str(exc))
        else:
            warn("PDF 转换试跑", f"{topic}/expert-pdf 无 PDF，跳过")
    else:
        warn("notes/", "无主题子目录，跳过 PDF 试跑")

    print()
    if all_ok:
        print("检查通过。可运行 /industry-research {topic}")
        return 0
    print("部分检查未通过。")
    return 1


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    raise SystemExit(main())
