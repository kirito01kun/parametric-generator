"""Your own saved designs: named sets of settings, one small JSON file each (docs/decisions/0010-saved-designs.md).

    designs/<generator id>/<design id>.json
        {"name": "Tall blue vase", "generator": "vase", "generator_version": "0.4.0",
         "saved": "2026-12-20T17:09:00+00:00", "values": {...every setting...}}

A design stores *every* setting (a preset stores only what it changes), so it keeps its shape if a default changes later.
The design id is the file name, made from the name when the design is first saved; renaming changes only the name.
Settings are checked with the generator before they are saved, so a stored design always loads.

The folder is `designs/` in the repository, or the one named by the PG_DESIGNS_DIR environment variable.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_DIR = Path(__file__).resolve().parents[2] / "designs"
MAX_NAME_CHARS = 60
MAX_PER_GENERATOR = 500
_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


class DesignError(ValueError):
    """The request cannot be done (bad name, impossible settings, too many designs). The message is for the person."""


class DesignNotFound(KeyError):
    pass


def designs_dir() -> Path:
    return Path(os.environ.get("PG_DESIGNS_DIR") or DEFAULT_DIR)


def clean_name(name: Any) -> str:
    if not isinstance(name, str):
        raise DesignError("Give the design a name.")
    text = " ".join(name.split())
    if not text:
        raise DesignError("Give the design a name.")
    if len(text) > MAX_NAME_CHARS:
        raise DesignError(f"The name is too long ({len(text)} characters; the limit is {MAX_NAME_CHARS}).")
    if any(unicodedata.category(c).startswith("C") for c in text):
        raise DesignError("The name has characters that cannot be used.")
    return text


def slugify(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")[:48].strip("-")
    return slug or "design"


def _folder(generator_id: str) -> Path:
    if not _ID.match(generator_id):
        raise DesignNotFound(f"Unknown generator '{generator_id}'.")
    return designs_dir() / generator_id


def _file(generator_id: str, design_id: str) -> Path:
    if not _ID.match(design_id):
        raise DesignNotFound(f"No design '{design_id}'.")
    return _folder(generator_id) / f"{design_id}.json"


def _checked_values(gen, values: Any) -> dict[str, Any]:
    """The values for the generator's own settings only, after the generator has accepted them."""
    if not isinstance(values, dict):
        raise DesignError("The settings must be an object of names and values.")
    known = {k: v for k, v in values.items() if k in gen.Params.model_fields}
    try:
        gen.Params(**known)
    except ValueError as err:  # pydantic's ValidationError is a ValueError
        errors = getattr(err, "errors", None)
        if errors:
            text = "; ".join(
                f"{e['loc'][0]}: {e['msg'].removeprefix('Value error, ')}" if e["loc"] else e["msg"].removeprefix("Value error, ")
                for e in errors()
            )
        else:
            text = str(err)
        raise DesignError(f"These settings cannot be saved because they cannot be built: {text}") from None
    return json.loads(json.dumps(known))  # plain JSON (tuples become lists), nothing else gets in


def _write(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def _public(design_id: str, data: dict[str, Any], current_version: str | None = None) -> dict[str, Any]:
    out = {
        "id": design_id,
        "name": data["name"],
        "generator": data["generator"],
        "generator_version": data.get("generator_version", ""),
        "saved": data.get("saved", ""),
        "values": data["values"],
    }
    if current_version is not None:
        out["outdated"] = bool(out["generator_version"]) and out["generator_version"] != current_version
    return out


def _load(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("name"), str) or not isinstance(data.get("values"), dict):
        return None
    return data


def list_designs(gen) -> list[dict[str, Any]]:
    """Every readable design of the generator, by name (a damaged file is skipped, never fatal)."""
    folder = _folder(gen.id)
    if not folder.is_dir():
        return []
    out = []
    for path in sorted(folder.glob("*.json")):
        data = _load(path)
        if data is not None and _ID.match(path.stem):
            data.setdefault("generator", gen.id)
            out.append(_public(path.stem, data, gen.version))
    return sorted(out, key=lambda d: (d["name"].casefold(), d["id"]))


def get_design(gen, design_id: str) -> dict[str, Any]:
    path = _file(gen.id, design_id)
    data = _load(path) if path.is_file() else None
    if data is None:
        raise DesignNotFound(f"No design '{design_id}'.")
    data.setdefault("generator", gen.id)
    return _public(design_id, data, gen.version)


def create_design(gen, name: Any, values: Any) -> dict[str, Any]:
    """Save a new design. The id comes from the name; a taken id gets -2, -3, ... so nothing is overwritten."""
    name = clean_name(name)
    checked = _checked_values(gen, values)
    folder = _folder(gen.id)
    if folder.is_dir() and len(list(folder.glob("*.json"))) >= MAX_PER_GENERATOR:
        raise DesignError(f"There are already {MAX_PER_GENERATOR} designs; delete some first.")
    base = slugify(name)
    design_id, n = base, 1
    while _file(gen.id, design_id).exists():
        n += 1
        design_id = f"{base[:60]}-{n}"
    data = {
        "name": name,
        "generator": gen.id,
        "generator_version": gen.version,
        "saved": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "values": checked,
    }
    _write(_file(gen.id, design_id), data)
    return _public(design_id, data, gen.version)


def update_design(gen, design_id: str, *, name: Any = None, values: Any = None) -> dict[str, Any]:
    """Rename a design, replace its settings with new ones, or both. Replacing settings records the current generator version."""
    if name is None and values is None:
        raise DesignError("Nothing to change: give a new name or new settings.")
    path = _file(gen.id, design_id)
    data = _load(path) if path.is_file() else None
    if data is None:
        raise DesignNotFound(f"No design '{design_id}'.")
    if name is not None:
        data["name"] = clean_name(name)
    if values is not None:
        data["values"] = _checked_values(gen, values)
        data["generator_version"] = gen.version
        data["saved"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    data["generator"] = gen.id
    _write(path, data)
    return _public(design_id, data, gen.version)


def delete_design(gen, design_id: str) -> None:
    path = _file(gen.id, design_id)
    if not path.is_file():
        raise DesignNotFound(f"No design '{design_id}'.")
    path.unlink()
