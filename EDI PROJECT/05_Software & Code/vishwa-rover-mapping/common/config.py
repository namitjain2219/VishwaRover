"""Loads config.yaml and gives project-relative paths (habit #5: pathlib, no C:\\ paths)."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def load_config(path: Path | None = None) -> dict:
    path = path or ROOT / "config.yaml"
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def project_dir(relative: str) -> Path:
    """Folder from config.yaml (e.g. 'data') as a full path; created if missing."""
    p = ROOT / relative
    p.mkdir(parents=True, exist_ok=True)
    return p
