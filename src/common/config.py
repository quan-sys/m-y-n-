"""Canonical YAML configuration loader for config/screener.yaml."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = ROOT / "config" / "screener.yaml"


def load_screener_config(path: str | Path = DEFAULT_CONFIG_PATH) -> dict[str, Any]:
    """Load config/screener.yaml with real YAML scalar types (bool, int, float, str)."""
    config_path = Path(path)
    loaded = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if loaded is None:
        return {}
    if not isinstance(loaded, dict):
        raise ValueError(f"Expected mapping in {config_path}, got {type(loaded).__name__}")
    return dict(loaded)
