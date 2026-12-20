"""The gallery: a picture of every preset, kept in gallery/<generator id>/ (committed, small).

    python cli/main.py gallery vase          # draw them all (about a minute)
    python cli/main.py gallery vase --check  # only say which pictures are missing or out of date

The pictures are shown by the preset picker in the web app and are used for listings. A manifest next to
them records, per preset, a digest of everything that decides the picture (generator id and version, the
preset's values, the picture size). `stale_presets()` compares it, and `core/tests/test_gallery.py`
fails when a preset or the generator changed without a new picture. A geometry change without a version
bump cannot be seen this way: bump the generator's version when its shapes change.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from . import registry
from .collage import THUMB_H, THUMB_W, render_thumbnail
from .contract import Generator

GALLERY_DIR = registry.GENERATORS_DIR.parent / "gallery"
MANIFEST = "manifest.json"


def gallery_dir(generator_id: str) -> Path:
    return GALLERY_DIR / generator_id


def load_presets(generator_id: str) -> dict[str, dict]:
    path = registry.GENERATORS_DIR / generator_id / "presets.json"
    return json.loads(path.read_text()) if path.is_file() else {}


def preset_digest(gen: Generator, values: dict) -> str:
    """12 hex characters that change when the picture of this preset would change."""
    payload = json.dumps([gen.id, gen.version, values, THUMB_W, THUMB_H], sort_keys=True)
    return hashlib.sha1(payload.encode()).hexdigest()[:12]


def stale_presets(gen: Generator, presets: dict[str, dict], out_dir: Path) -> list[str]:
    """Names of presets whose picture is missing or was made for different settings."""
    manifest_path = out_dir / MANIFEST
    known = json.loads(manifest_path.read_text()).get("presets", {}) if manifest_path.is_file() else {}
    return [
        name
        for name, values in presets.items()
        if not (out_dir / f"{name}.png").is_file() or known.get(name) != preset_digest(gen, values)
    ]


def _describe(values: dict) -> str:
    return ", ".join(f"{k}={json.dumps(v) if isinstance(v, list) else v}" for k, v in values.items()) or "all defaults"


def render_gallery(gen: Generator, presets: dict[str, dict], out_dir: Path, only: list[str] | None = None) -> list[str]:
    """Draw the pictures (all, or only the named presets), then rewrite the manifest and the index. Returns the names drawn."""
    out_dir.mkdir(parents=True, exist_ok=True)
    drawn = []
    for name, values in presets.items():
        if only is not None and name not in only:
            continue
        mesh = gen.build(gen.Params(**values))
        (out_dir / f"{name}.png").write_bytes(render_thumbnail(mesh))
        drawn.append(name)

    manifest = {
        "generator": gen.id,
        "version": gen.version,
        "presets": {name: preset_digest(gen, values) for name, values in presets.items() if (out_dir / f"{name}.png").is_file()},
    }
    (out_dir / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n")

    lines = [f"# {gen.name}: presets", "", f"Made by `python cli/main.py gallery {gen.id}` (generator v{gen.version}). Do not edit by hand.", ""]
    for name, values in presets.items():
        lines += [f"### {name.replace('-', ' ').capitalize()}", "", f"![{name}]({name}.png)", "", f"`{name}`: {_describe(values)}", ""]
    (out_dir / "README.md").write_text("\n".join(lines))
    return drawn
