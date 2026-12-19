"""Find generators in the generators/ folder."""
from __future__ import annotations

import importlib
from pathlib import Path

from .contract import Generator

GENERATORS_DIR = Path(__file__).resolve().parents[2] / "generators"


def available() -> list[str]:
    """Ids of folders in generators/ that contain a generator.py (ignores names starting with _)."""
    return sorted(
        p.name
        for p in GENERATORS_DIR.iterdir()
        if p.is_dir() and not p.name.startswith("_") and (p / "generator.py").is_file()
    )


def get(generator_id: str) -> Generator:
    if generator_id not in available():
        raise KeyError(f"Unknown generator '{generator_id}'. Available: {', '.join(available()) or 'none'}")
    module = importlib.import_module(f"generators.{generator_id}.generator")
    return module.GENERATOR
