from __future__ import annotations

from pathlib import Path

CONFIG_DIRNAME = "config"
REPORTS_DIRNAME = "reports"
NOTES_DIRNAME = "notes"
CACHE_DIRNAME = "data/cache"

EXPERT_PDF_SUBDIR = "expert-pdf"
EXPERT_MD_SUBDIR = "expert-md"
EXPERT_NOTES_SUBDIR = "expert"
SELF_NOTES_SUBDIR = "self"

ENV_FILE_CANDIDATES = (
    "industry-research.env",
    ".env",
)

CONFIG_FILE_CANDIDATES = (
    "industry-research.yaml",
    "config.yaml",
)

TEMPLATE_FILE_CANDIDATES = (
    "industry-research-report-template.md",
    "report-template.md",
)


def find_existing_path(directory: Path, candidates: tuple[str, ...]) -> Path | None:
    for candidate in candidates:
        path = directory / candidate
        if path.is_file():
            return path
    return None


def preferred_path(directory: Path, candidates: tuple[str, ...]) -> Path:
    return directory / candidates[0]


def find_workspace_root(start_dir: Path) -> Path:
    current = start_dir.resolve()
    for candidate in (current, *current.parents):
        config_dir = candidate / CONFIG_DIRNAME
        if find_existing_path(config_dir, CONFIG_FILE_CANDIDATES):
            return candidate
    raise FileNotFoundError(
        "Could not locate industry-research workspace root from "
        f"{start_dir} by searching for config files"
    )


def resolve_config_dir(workspace_root: Path) -> Path:
    return workspace_root / CONFIG_DIRNAME


def resolve_config_path(config_dir: Path) -> Path:
    return find_existing_path(config_dir, CONFIG_FILE_CANDIDATES) or preferred_path(
        config_dir, CONFIG_FILE_CANDIDATES
    )


def resolve_env_path(config_dir: Path) -> Path:
    return find_existing_path(config_dir, ENV_FILE_CANDIDATES) or preferred_path(
        config_dir, ENV_FILE_CANDIDATES
    )


def resolve_template_path(workspace_root: Path) -> Path:
    templates_dir = workspace_root / "templates"
    existing = find_existing_path(templates_dir, TEMPLATE_FILE_CANDIDATES)
    return existing or preferred_path(templates_dir, TEMPLATE_FILE_CANDIDATES)


def resolve_reports_dir(workspace_root: Path) -> Path:
    return workspace_root / REPORTS_DIRNAME


def resolve_notes_dir(workspace_root: Path, topic: str) -> Path:
    return workspace_root / NOTES_DIRNAME / topic


def resolve_expert_pdf_dir(workspace_root: Path, topic: str) -> Path:
    return resolve_notes_dir(workspace_root, topic) / EXPERT_PDF_SUBDIR


def resolve_expert_md_dir(workspace_root: Path, topic: str) -> Path:
    return resolve_notes_dir(workspace_root, topic) / EXPERT_MD_SUBDIR


def resolve_expert_notes_dir(workspace_root: Path, topic: str) -> Path:
    return resolve_notes_dir(workspace_root, topic) / EXPERT_NOTES_SUBDIR


def resolve_self_notes_dir(workspace_root: Path, topic: str) -> Path:
    return resolve_notes_dir(workspace_root, topic) / SELF_NOTES_SUBDIR


def resolve_cache_dir(workspace_root: Path) -> Path:
    return workspace_root / CACHE_DIRNAME


def resolve_manifest_path(workspace_root: Path, topic: str) -> Path:
    return resolve_cache_dir(workspace_root) / f"kb-manifest-{topic}.json"


def resolve_marker_tmp_dir(workspace_root: Path, topic: str) -> Path:
    return resolve_cache_dir(workspace_root) / "marker-tmp" / topic
