"""Prompt templates (YAML-authored)."""
from __future__ import annotations

from pathlib import Path

import yaml

PROMPTS_DIR = Path(__file__).parent


def load_prompt(name: str) -> dict:
    """Load a prompt template YAML by stem (e.g. 'persona' -> persona.yaml)."""
    path = PROMPTS_DIR / f"{name}.yaml"
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)
