"""Rough print time, filament and cost for a model, from the active printer profile (no slicer involved).

    est = estimate(mesh, printer)      # None when the mesh is not a solid
    est["weight_g"], est["filament_m"], est["time_min"], est["cost"]

How it works (all numbers from `config/printers.json`, see `printers.PrintSettings`):

* extrusion width w = 1.1 x nozzle, layer height h
* solid skin  = side area x (perimeters x w)  +  flat top/bottom area x (top/bottom layers x h),
  capped at the model volume (a thin wall is solid all the way through)
* infill      = (volume - skin) x infill fraction
* printed volume = skin + infill
* filament length = printed volume / cross-section of the filament; weight = printed volume x material density
* time = printed volume / flow  +  layers x per-layer overhead,  flow = min(max flow, speed x w x h)

This is an estimate. It does not know about supports, brims, retractions, acceleration or your slicer's
choices, so expect a slicer to differ (usually by tens of percent). Use it to compare designs and to plan.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import trimesh

from .printers import Printer, material_density

FLAT_NORMAL_Z = 0.99  # a face this close to horizontal counts as top/bottom skin
WIDTH_FACTOR = 1.1  # extrusion width as a multiple of the nozzle


def estimate(mesh: trimesh.Trimesh, printer: Printer) -> dict[str, Any] | None:
    if not (mesh.is_watertight and mesh.is_winding_consistent and mesh.volume > 0):
        return None
    s = printer.print_settings
    width = WIDTH_FACTOR * printer.nozzle_mm
    layer = printer.layer_height_mm
    volume = float(mesh.volume)

    flat = np.abs(mesh.face_normals[:, 2]) > FLAT_NORMAL_Z
    flat_area = float(mesh.area_faces[flat].sum())
    side_area = float(mesh.area_faces[~flat].sum())
    skin = min(volume, side_area * s.perimeters * width + flat_area * s.top_bottom_layers * layer)
    printed = skin + (volume - skin) * s.infill_percent / 100.0

    filament_area = math.pi * (s.filament_diameter_mm / 2) ** 2
    length_mm = printed / filament_area
    weight_g = printed / 1000.0 * material_density(printer.material)

    flow = min(s.max_flow_mm3_s, s.print_speed_mm_s * width * layer)
    layers = math.ceil(float(mesh.bounds[1][2] - mesh.bounds[0][2]) / layer)
    seconds = printed / flow + layers * s.layer_overhead_s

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
        },
    }


def format_duration(minutes: float) -> str:
    """'45 min', '2 h 05 min'."""
    m = int(round(minutes))
    return f"{m} min" if m < 60 else f"{m // 60} h {m % 60:02d} min"
