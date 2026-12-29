"""Rough print time, filament and cost for a model, from the active printer profile (no slicer involved).

    est = estimate(mesh, printer)      # None when the mesh is not a solid
    est["weight_g"], est["filament_m"], est["time_min"], est["cost"]

How it works (all numbers from `config/printers.json`, see `printers.PrintSettings`):

* extrusion width w = 1.1 x nozzle, layer height h
* solid skin  = side area x (perimeters x w)  +  flat top/bottom area x (top/bottom layers x h),
  capped at the model volume (a thin wall is solid all the way through)
* an extruded line is a rounded strip, not a rectangle, so skin plastic = skin x (1 - h/w x (1 - pi/4))
  (about 0.90); infill density is already a share of the volume, so it is not corrected
* infill      = (volume - skin) x infill fraction
* printed volume = skin + infill
* filament length = printed volume / cross-section of the filament; weight = printed volume x material density
* time, layer by layer (every layer after the first is treated as an average one):
      layer = max(min_layer_time, volume per layer / flow + layer_overhead + turn_penalty x turns)
      time  = start_overhead + first layer volume / first_layer_flow + layers x layer
  flow = min(max flow, speed x w x h); turns = how winding the outline is (outline.py); the first layer is
  the bed contact area x h. With the optional settings left at their defaults this is the older, simpler
  formula: printed volume / flow + layers x overhead.

This is an estimate. It does not know about supports, brims, retractions or your slicer's choices. For the
shipped Bambu Lab A1 mini profile it was fitted against 26 real slices (docs/decisions/0012): typically within
7 %, worst cases about 17 %, with weight within about 3 %. Use it to compare designs and to plan.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import trimesh

from .outline import outline_turns
from .printers import Printer, material_density
from .validate import bed_contact_area

FLAT_NORMAL_Z = 0.99  # a face this close to horizontal counts as top/bottom skin
WIDTH_FACTOR = 1.1  # extrusion width as a multiple of the nozzle


def line_area_factor(width: float, layer: float) -> float:
    """Cross-section of a rounded extruded line relative to width x layer height."""
    return 1.0 - (layer / width) * (1.0 - math.pi / 4.0)


def estimate(mesh: trimesh.Trimesh, printer: Printer, generator_id: str | None = None) -> dict[str, Any] | None:
    if not (mesh.is_watertight and mesh.is_winding_consistent and mesh.volume > 0):
        return None
    s = printer.print_settings_for(generator_id)  # the printer's own numbers for this kind of object, if it has them
    width = WIDTH_FACTOR * printer.nozzle_mm
    layer = printer.layer_height_mm
    volume = float(mesh.volume)

    flat = np.abs(mesh.face_normals[:, 2]) > FLAT_NORMAL_Z
    flat_area = float(mesh.area_faces[flat].sum())
    side_area = float(mesh.area_faces[~flat].sum())
    skin = min(volume, side_area * s.perimeters * width + flat_area * s.top_bottom_layers * layer)
    printed = skin * line_area_factor(width, layer) + (volume - skin) * s.infill_percent / 100.0

    filament_area = math.pi * (s.filament_diameter_mm / 2) ** 2
    length_mm = printed / filament_area
    weight_g = printed / 1000.0 * material_density(printer.material)

    flow = min(s.max_flow_mm3_s, s.print_speed_mm_s * width * layer)
    layers = math.ceil(float(mesh.bounds[1][2] - mesh.bounds[0][2]) / layer)

    seconds = s.start_overhead_s
    first_volume, later_layers = 0.0, layers
    if s.first_layer_flow_mm3_s is not None:
        first_volume = min(printed, bed_contact_area(mesh) * layer)
        seconds += first_volume / s.first_layer_flow_mm3_s
        later_layers = max(layers - 1, 0)
    if later_layers:
        turns = outline_turns(mesh) if s.turn_penalty_s > 0 else 0.0
        per_layer = (printed - first_volume) / later_layers / flow + s.layer_overhead_s + s.turn_penalty_s * turns
        seconds += later_layers * max(s.min_layer_time_s, per_layer)

    cost = None if printer.filament_cost_per_kg is None else weight_g / 1000.0 * printer.filament_cost_per_kg
    return {
        "printed_volume_cm3": round(printed / 1000.0, 2),
        "filament_m": round(length_mm / 1000.0, 2),
        "weight_g": round(weight_g, 1),
        "time_min": int(round(seconds / 60.0)),
        "cost": None if cost is None else round(cost, 2),
        "currency": printer.currency,
        "layers": layers,
        "assumptions": {
            "printer": printer.name,
            "material": printer.material,
            "nozzle_mm": printer.nozzle_mm,
            "layer_height_mm": layer,
            "perimeters": s.perimeters,
            "top_bottom_layers": s.top_bottom_layers,
            "infill_percent": s.infill_percent,
            "calibrated_for": generator_id if generator_id in printer.generator_settings else None,
        },
    }


def format_duration(minutes: float) -> str:
    """'45 min', '2 h 05 min'."""
    m = int(round(minutes))
    return f"{m} min" if m < 60 else f"{m // 60} h {m % 60:02d} min"
