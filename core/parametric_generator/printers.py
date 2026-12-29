"""Printer profiles: what the printer can do, read from `config/printers.json`.

A profile holds the build volumes (named print boxes, X, Y, Z in mm), the nozzle, the layer height, the
material and the safety margin. One profile is *active*; the rest of the tool (`build_volume.py`, the
checks, the API) reads its limits from it. Adding or editing a printer needs no code change.

Which file and profile:
    PG_PRINTERS_FILE   path of another profiles file (default: config/printers.json in the repository)
    PG_PRINTER         id of the profile to use (default: the file's "active")

The file is checked when it is loaded, and a mistake names the file, the profile and the field.
"""
from __future__ import annotations

import json
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

DEFAULT_FILE = Path(__file__).resolve().parents[2] / "config" / "printers.json"
REQUIRED_VOLUMES = ("wide", "tall")  # the built-in presets name them
_NAME = re.compile(r"^[a-z][a-z0-9_-]{0,31}$")

Dimension = Annotated[float, Field(gt=0, le=2000)]


class PrinterProfileError(ValueError):
    """The printer profiles file cannot be used. The message says what to fix."""


class Material(BaseModel):
    model_config = ConfigDict(extra="forbid")
    density_g_cm3: float = Field(gt=0.5, lt=5)


class PrintSettings(BaseModel):
    """What the slicer would be set to. Only used for the rough estimates (estimate.py)."""
    model_config = ConfigDict(extra="forbid")
    perimeters: int = Field(2, ge=1, le=10, description="wall lines")
    top_bottom_layers: int = Field(4, ge=0, le=30)
    infill_percent: float = Field(15, ge=0, le=100)
    print_speed_mm_s: float = Field(45, gt=0, le=500, description="average speed, below the printer's top speed")
    max_flow_mm3_s: float = Field(11, gt=0, le=100, description="most plastic the hot end melts per second")
    layer_overhead_s: float = Field(3, ge=0, le=120, description="travel, retraction and layer change per layer")
    filament_diameter_mm: float = Field(1.75, gt=0, le=4)
    # The next four are optional refinements for fast printers (see docs/decisions/0012). At their defaults
    # they do nothing, so a profile written before they existed gives the same estimate as before.
    min_layer_time_s: float = Field(0, ge=0, le=60, description="a layer is never printed faster than this: the slicer slows down to let it cool (0 = off)")
    first_layer_flow_mm3_s: float | None = Field(None, gt=0, le=100, description="plastic per second on the slow first layer (leave out to treat it like any layer)")
    start_overhead_s: float = Field(0, ge=0, le=3600, description="fixed time per print: start G-code, priming, preparation")
    turn_penalty_s: float = Field(0, ge=0, le=20, description="extra seconds per layer for each full turn of the outline: ribs, flutes and corners keep the toolhead from reaching full speed")


class Printer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = ""  # filled in from the key
    name: str = Field(min_length=1, max_length=80)
    nozzle_mm: float = Field(ge=0.1, le=2.0)
    layer_height_mm: float = Field(gt=0, le=1.5)
    material: str
    safety_margin_mm: float = Field(5, ge=0, le=50)
    filament_cost_per_kg: float | None = Field(None, ge=0, description="in `currency`; leave out to skip the cost estimate")
    currency: str = Field("USD", min_length=1, max_length=8)
    print_settings: PrintSettings = Field(default_factory=PrintSettings)
    # Settings that replace some of `print_settings` for one generator, keyed by generator id: how this printer prints that kind of object.
    # A thin-walled cookie cutter is slower and lighter on plastic per second than a vase (docs/decisions/0017).
    generator_settings: dict[str, dict[str, Any]] = Field(default_factory=dict)
    default_volume: str = "wide"
    build_volumes: dict[str, tuple[Dimension, Dimension, Dimension]]

    def print_settings_for(self, generator_id: str | None) -> PrintSettings:
        """The print settings to estimate with for this generator: the general ones with that generator's own values on top."""
        own = self.generator_settings.get(generator_id or "")
        if not own:
            return self.print_settings
        return PrintSettings(**{**self.print_settings.model_dump(), **own})

    @model_validator(mode="after")
    def _consistent(self):
        for generator_id, own in self.generator_settings.items():
            try:
                PrintSettings(**{**self.print_settings.model_dump(), **own})
            except ValueError as err:
                raise ValueError(f"generator_settings for '{generator_id}' are not valid print settings: {err}") from None
        if not self.build_volumes:
            raise ValueError("build_volumes is empty: give at least 'wide' and 'tall'")
        for name in self.build_volumes:
            if not _NAME.match(name):
                raise ValueError(
                    f"volume name '{name}' is not allowed: use lowercase letters, digits, - and _, starting with a letter"
                )
        missing = [n for n in REQUIRED_VOLUMES if n not in self.build_volumes]
        if missing:
            raise ValueError(f"build_volumes must include {', '.join(REQUIRED_VOLUMES)} (missing: {', '.join(missing)})")
        if self.default_volume not in self.build_volumes:
            raise ValueError(
                f"default_volume '{self.default_volume}' is not one of the volumes: {', '.join(self.build_volumes)}"
            )
        if self.layer_height_mm > self.nozzle_mm:
            raise ValueError(
                f"layer_height_mm ({self.layer_height_mm:g}) is larger than nozzle_mm ({self.nozzle_mm:g}): "
                "a layer cannot be taller than the nozzle opening"
            )
        for name, box in self.build_volumes.items():
            smallest = min(box)
            if 2 * self.safety_margin_mm >= smallest:
                raise ValueError(
                    f"safety_margin_mm ({self.safety_margin_mm:g}) leaves no room in volume '{name}' "
                    f"(smallest side {smallest:g} mm)"
                )
        return self

    def safe_size(self, volume: str) -> tuple[float, float, float]:
        x, y, z = self.build_volumes[volume]
        m = 2 * self.safety_margin_mm
        return (x - m, y - m, z - m)


class PrinterFile(BaseModel):
    model_config = ConfigDict(extra="ignore")  # "_help" and friends
    active: str
    materials: dict[str, Material]
    printers: dict[str, Printer]

    @model_validator(mode="after")
    def _links(self):
        if not self.printers:
            raise ValueError("printers is empty")
        for pid, printer in self.printers.items():
            if not _NAME.match(pid):
                raise ValueError(f"printer id '{pid}' is not allowed: use lowercase letters, digits, - and _")
            printer.id = pid
            if printer.material not in self.materials:
                raise ValueError(
                    f"printer '{pid}': unknown material '{printer.material}'. Known: {', '.join(self.materials)}"
                )
        if self.active not in self.printers:
            raise ValueError(f"active printer '{self.active}' is not defined. Known: {', '.join(self.printers)}")
        return self


def _format(err: ValidationError, path: Path) -> str:
    lines = [f"Printer profiles file {path} has a problem:"]
    for e in err.errors():
        where = ".".join(str(p) for p in e["loc"]) or "(file)"
        lines.append(f"  - {where}: {e['msg'].removeprefix('Value error, ')}")
    return "\n".join(lines)


def load_file(path: Path | str) -> PrinterFile:
    path = Path(path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise PrinterProfileError(f"Printer profiles file not found: {path}") from None
    except json.JSONDecodeError as err:
        raise PrinterProfileError(f"Printer profiles file {path} is not valid JSON (line {err.lineno}, column {err.colno}): {err.msg}") from None
    try:
        return PrinterFile.model_validate(raw)
    except ValidationError as err:
        raise PrinterProfileError(_format(err, path)) from None


def profiles_path() -> Path:
    return Path(os.environ.get("PG_PRINTERS_FILE") or DEFAULT_FILE)


def select(file: PrinterFile, printer_id: str | None = None) -> Printer:
    """The profile with this id, or the file's active one."""
    pid = printer_id or file.active
    if pid not in file.printers:
        raise PrinterProfileError(f"Unknown printer '{pid}'. Known: {', '.join(file.printers)}")
    return file.printers[pid]


@lru_cache(maxsize=1)
def _loaded(path: str, printer_id: str | None) -> tuple[PrinterFile, Printer]:
    f = load_file(path)
    return f, select(f, printer_id)


def active_printer() -> Printer:
    """The profile in use (the file is read once per run; restart to pick up edits)."""
    return _loaded(str(profiles_path()), os.environ.get("PG_PRINTER") or None)[1]


def all_printers() -> dict[str, Printer]:
    return dict(_loaded(str(profiles_path()), os.environ.get("PG_PRINTER") or None)[0].printers)


def material_density(name: str) -> float:
    return _loaded(str(profiles_path()), os.environ.get("PG_PRINTER") or None)[0].materials[name].density_g_cm3


def describe_printer(p: Printer) -> dict:
    """Plain data for the API and the command line."""
    return {
        "id": p.id,
        "name": p.name,
        "nozzle_mm": p.nozzle_mm,
        "layer_height_mm": p.layer_height_mm,
        "material": p.material,
        "material_density_g_cm3": material_density(p.material) if p.id in all_printers() else None,
        "safety_margin_mm": p.safety_margin_mm,
        "filament_cost_per_kg": p.filament_cost_per_kg,
        "currency": p.currency,
        "print_settings": p.print_settings.model_dump(),
        "default_volume": p.default_volume,
        "volumes": {n: {"print_box_mm": list(b), "safe_size_mm": list(p.safe_size(n))} for n, b in p.build_volumes.items()},
    }
