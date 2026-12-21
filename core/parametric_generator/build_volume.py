"""Print box variants: the printer's build volume can be used in different orientations.

The variants are read from the active printer profile (config/printers.json). The table below
describes the shipped profile.

A generator that cares about orientation adds a `build_volume` parameter (one of the names below).
Its parameter limits are then checked against the safe size (print box minus margins) of the
chosen variant. `validate()` takes the same safe size, so every check agrees.

    wide   180 x 150 x 100 mm   low, broad things: frames, plates, ornaments, coasters, wall art
    tall   100 x 150 x 180 mm   tall things: vases, lamp bases

With the 2.5 mm margin per side of the shipped profile, the largest model is 175 x 145 x 95 mm wide
and 95 x 145 x 175 mm tall (docs/decisions/0014-print-envelope-and-margin.md).

To add a variant, add it to `build_volumes` in config/printers.json; generators pick it up
(their `build_volume` choice is built from this table).
"""
from __future__ import annotations

import copy
from typing import Any

from .printers import active_printer

# The variants come from the active printer profile (core/parametric_generator/printers.py,
# config/printers.json), so a new box is a change to that file, not to code.
_PRINTER = active_printer()
BUILD_VOLUMES_MM: dict[str, tuple[float, float, float]] = {n: tuple(b) for n, b in _PRINTER.build_volumes.items()}  # type: ignore[misc]
DEFAULT_VOLUME = _PRINTER.default_volume  # used by generators that have no `build_volume` parameter
SAFETY_MARGIN_MM = _PRINTER.safety_margin_mm  # per side: brim/skirt, bed edges, slicer placement


def print_box(name: str) -> tuple[float, float, float]:
    try:
        return BUILD_VOLUMES_MM[name]
    except KeyError:
        raise KeyError(f"Unknown build volume '{name}'. Available: {', '.join(BUILD_VOLUMES_MM)}") from None


def safe_size(name: str) -> tuple[float, float, float]:
    """Largest model (X, Y, Z in mm) allowed in the variant: the print box minus the margin on every side."""
    return tuple(side - 2 * SAFETY_MARGIN_MM for side in print_box(name))  # type: ignore[return-value]


def describe(name: str) -> str:
    """'tall (100 x 150 x 180 mm)'"""
    x, y, z = print_box(name)
    return f"{name} ({x:g} \u00d7 {y:g} \u00d7 {z:g} mm)"


# The loosest limits over all variants: parameter fields use these as their hard range, and the
# selected variant narrows them (validators and cap_schema).
ENVELOPE_XY_MM = max(min(safe_size(n)[:2]) for n in BUILD_VOLUMES_MM)  # widest round shape (diameter)
ENVELOPE_HEIGHT_MM = max(safe_size(n)[2] for n in BUILD_VOLUMES_MM)


def volume_name_of(params: Any) -> str:
    """The variant chosen in a generator's parameters (default variant if it has no such parameter)."""
    return getattr(params, "build_volume", DEFAULT_VOLUME)


def default_volume_of(params_cls: type) -> str:
    field = getattr(params_cls, "model_fields", {}).get("build_volume")
    return field.default if field is not None and field.default in BUILD_VOLUMES_MM else DEFAULT_VOLUME


# Which part of the safe size a parameter is limited by. A generator marks a field with
# `json_schema_extra={"limit_axis": "<axis>"}` and the form's slider maximum follows the variant
# (for a list of points, the last number of every point).
LIMIT_AXES = ("x", "y", "z", "diameter", "radius")


def _axis_limit(axis: str, safe: tuple[float, float, float]) -> float:
    if axis == "x":
        return safe[0]
    if axis == "y":
        return safe[1]
    if axis == "z":
        return safe[2]
    if axis == "diameter":
        return min(safe[:2])
    if axis == "radius":
        return min(safe[:2]) / 2
    raise ValueError(f"Unknown limit_axis '{axis}'. Use one of: {', '.join(LIMIT_AXES)}")


def cap_schema(schema: dict, volume: str) -> dict:
    """Copy of a parameter JSON Schema whose size parameters have their maximum lowered to the variant."""
    safe = safe_size(volume)
    out = copy.deepcopy(schema)
    for prop in out.get("properties", {}).values():
        axis = prop.get("limit_axis")
        if axis is None:
            continue
        limit = _axis_limit(axis, safe)
        if prop.get("type") == "array":
            # a list of points: the limit applies to the last number of each point (see generators/vase)
            last = prop.get("items", {}).get("prefixItems", [{}])[-1]
            if "maximum" in last:
                last["maximum"] = min(last["maximum"], limit)
                prop["default"] = [[*pt[:-1], min(pt[-1], last["maximum"])] for pt in prop.get("default", [])]
        elif "maximum" in prop:
            prop["maximum"] = min(prop["maximum"], limit)
            if isinstance(prop.get("default"), (int, float)):
                prop["default"] = min(prop["default"], prop["maximum"])
    return out
