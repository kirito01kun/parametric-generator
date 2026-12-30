"""Snack Pot with Lid v0.1: a pot and a lid that press together, laid out side by side as two closed shells (docs/decisions/0015, 0018).

Round, square, hexagonal or octagonal pot with straight or flared walls and a solid floor. The lid is a disc with a short hollow plug
that presses into the pot's mouth. Both are drawn the way they are printed: the pot upright, the lid upside down (its top face on the bed),
so neither needs supports and the top of the lid is smooth.

Sizes (all in mm, `rho` is the distance to the middle of a flat face when the corners are at distance 1, 1 for a round pot):

    pot rim half-width     W/2                          (W is the width across the flats, or the diameter)
    pot base half-width    W/2 - taper
    wall measured sideways wall / cos(lean)             (so the wall is `wall_mm` thick square to a flared wall)
    inside of the pot      the outside moved in by the wall, from the floor (z = floor) up to the rim
    lid disc               half-width W/2 + overhang, `lid_thickness` thick
    plug                   outer half-width = inside of the rim - clearance, `plug_height` tall, `plug_wall` thick; both of its faces lean
                           inward with height like the pot's wall, so it enters the flared pot without touching it

A polygon is the circle-through-the-corners scaled by `shape_factor` (geometry.py), so every size above is divided by `rho` to get the
radius of the corners. The pot and the lid are checked against the print box one by one, not together (docs/decisions/0015).
"""
from __future__ import annotations

import math
from typing import Literal

import numpy as np
import trimesh
from pydantic import BaseModel, Field, model_validator

from parametric_generator.build_volume import (
    BUILD_VOLUMES_MM,
    ENVELOPE_HEIGHT_MM,
    ENVELOPE_XY_MM,
    describe,
    safe_size,
)
from parametric_generator.contract import Generator

from .geometry import flat_factor, outline_extent, points_around, revolve

SIDES = {"round": 0, "square": 4, "hexagon": 6, "octagon": 8}
MIN_BASE_HALF_WIDTH_MM = 12.0  # the pot must stand on a base at least this wide (half of it: 24 mm across)
MIN_DEPTH_BELOW_PLUG_MM = 6.0  # the inside must be this much deeper than the plug, so the lid does not bottom out and there is room for a snack
MAX_LEAN_DEG = 40.0            # a wall leaning out more than this would need supports (the overhang check says 45)
MIN_INNER_HALF_WIDTH_MM = 8.0  # the inside of the lid's plug must be at least this wide (half of it: 16 mm across)
CHAMFER_MM = 0.8               # the plug's tip is rounded off this much so it finds the mouth of the pot
POT_SOFT_SHAPES = ("square", "hexagon", "octagon")


class SnackPotParams(BaseModel):
    build_volume: Literal[tuple(BUILD_VOLUMES_MM)] = Field(  # type: ignore[valid-type]  # names come from config/printers.json
        "wide",
        description="Print box each part must fit (the pot and the lid are checked one by one): " + ", ".join(describe(n) for n in BUILD_VOLUMES_MM),
    )
    print_part: Literal["both", "pot", "lid"] = Field(
        "both", description="Both side by side in one file, or only the pot, or only the lid (to print them in separate runs)"
    )
    shape: Literal["round", "square", "hexagon", "octagon"] = Field("round", description="Outline of the pot and lid")
    corner_softness: float = Field(
        0.35, ge=0, le=1, description="Rounds the corners of a polygon: 0 sharp, 1 a circle (ignored when round)",
        json_schema_extra={"show_when": {"shape": list(POT_SOFT_SHAPES)}},
    )
    width_mm: float = Field(
        70.0, ge=30, le=ENVELOPE_XY_MM,
        description="Width of the pot at the rim: the diameter, or across the flats for a polygon",
        json_schema_extra={"limit_axis": "diameter"},
    )
    height_mm: float = Field(
        60.0, ge=25, le=ENVELOPE_HEIGHT_MM, description="Height of the pot", json_schema_extra={"limit_axis": "z"}
    )
    taper_mm: float = Field(6.0, ge=0, le=30, description="How much narrower the base is than the rim, on each side (0 = straight walls)")
    wall_mm: float = Field(1.6, ge=0.8, le=4.0, description="Wall thickness of the pot (four printed lines at 1.6 mm)")
    floor_mm: float = Field(2.0, ge=1.0, le=6.0, description="Thickness of the pot's floor")
    lid_thickness_mm: float = Field(2.4, ge=1.2, le=6.0, description="Thickness of the lid's disc")
    lid_overhang_mm: float = Field(2.0, ge=0, le=6.0, description="How far the lid's disc sticks out past the pot's wall (a lip to lift it by)")
    plug_height_mm: float = Field(5.0, ge=2.0, le=15.0, description="How deep the lid's plug goes into the pot")
    plug_wall_mm: float = Field(1.6, ge=1.0, le=4.0, description="Wall thickness of the lid's plug")
    clearance_mm: float = Field(
        0.25, ge=0.05, le=0.8,
        description="Gap between the plug and the inside of the pot, on each side. Smaller is tighter: tune it for your printer",
    )
    layout_gap_mm: float = Field(8.0, ge=3.0, le=30.0, description="Space between the pot and the lid when both are in one file")
    segments: int = Field(96, ge=48, le=240, description="Points around the outline (more is smoother; raised so every polygon corner is a point)")

    @model_validator(mode="after")
    def _fits(self) -> "SnackPotParams":
        s = _sizes(self)
        if s.base_half < MIN_BASE_HALF_WIDTH_MM:
            raise ValueError(
                f"The base would be only {2 * s.base_half:.0f} mm wide ({self.width_mm:g} mm rim, {self.taper_mm:g} mm taper on each side). "
                f"Make the taper smaller or the pot wider."
            )
        if s.lean_deg > MAX_LEAN_DEG:
            raise ValueError(
                f"Too flared: the wall leans out {s.lean_deg:.0f} degrees ({self.taper_mm:g} mm over {self.height_mm:g} mm); "
                f"the limit is {MAX_LEAN_DEG:g}. Make the taper smaller or the pot taller."
            )
        if self.height_mm - self.floor_mm < self.plug_height_mm + MIN_DEPTH_BELOW_PLUG_MM:
            raise ValueError(
                f"The pot is too low for its lid: the inside is {self.height_mm - self.floor_mm:g} mm deep and the plug is {self.plug_height_mm:g} mm. "
                f"Make the pot at least {self.floor_mm + self.plug_height_mm + MIN_DEPTH_BELOW_PLUG_MM:g} mm tall or the plug shorter."
            )
        if s.plug_inner_half_at_tip < MIN_INNER_HALF_WIDTH_MM:
            raise ValueError(
                f"The lid's plug would be too narrow ({2 * s.plug_inner_half_at_tip:.0f} mm across inside). "
                f"Make the pot wider or its wall or the plug wall thinner."
            )
        box = safe_size(self.build_volume)
        for name, (wx, wy, wz) in (("pot", s.pot_box), ("lid", s.lid_box)):
            if wx > box[0] or wy > box[1] or wz > box[2]:
                raise ValueError(
                    f"The {name} would be {wx:.0f} x {wy:.0f} x {wz:.0f} mm; the safe maximum of the {describe(self.build_volume)} print box is "
                    f"{box[0]:g} x {box[1]:g} x {box[2]:g} mm. Make it smaller or choose another build volume."
                )
        return self


class _Sizes:
    """The numbers the geometry and the checks share, worked out once from the parameters (all in mm unless said)."""

    def __init__(self, p: SnackPotParams):
        self.sides = SIDES[p.shape]
        self.softness = p.corner_softness if self.sides else 0.0
        self.rho = flat_factor(self.sides, self.softness)  # distance to a flat face when the corners are at 1
        # Everything below is a "radius of the corners": the measure divided by rho (a round pot has rho = 1).
        self.rim_half = p.width_mm / 2 / self.rho
        self.base_half = p.width_mm / 2 - p.taper_mm  # in mm across the flats (checked against the minimum)
        self.base_corner = (p.width_mm / 2 - p.taper_mm) / self.rho
        self.lean = math.atan2(p.taper_mm, p.height_mm)
        self.lean_deg = math.degrees(self.lean)
        self.wall_h = p.wall_mm / math.cos(self.lean) / self.rho  # the wall measured sideways
        self.slope = (self.rim_half - self.base_corner) / p.height_mm  # how fast the radius grows with height
        self.inner_rim = self.rim_half - self.wall_h
        self.plug_outer = self.inner_rim - p.clearance_mm / self.rho  # at the disc; it leans with the pot's wall
        self.plug_outer_tip = self.plug_outer - self.slope * p.plug_height_mm
        self.plug_inner = self.plug_outer - p.plug_wall_mm / self.rho  # the inside of the plug leans the same way, so its wall keeps its thickness
        self.plug_inner_tip = self.plug_outer_tip - p.plug_wall_mm / self.rho
        self.plug_inner_half_at_tip = self.plug_inner_tip * self.rho  # in mm across flats
        self.lid_half = self.rim_half + p.lid_overhang_mm / self.rho
        ex, ey = outline_extent(self.sides, self.softness)
        self.pot_box = (2 * self.rim_half * ex / 2, 2 * self.rim_half * ey / 2, p.height_mm)
        self.lid_box = (2 * self.lid_half * ex / 2, 2 * self.lid_half * ey / 2, p.lid_thickness_mm + p.plug_height_mm)


def _sizes(p: SnackPotParams) -> _Sizes:
    return _Sizes(p)


def pot_profile(p: SnackPotParams, s: _Sizes) -> list[tuple[float, float]]:
    """(radius of the corners, height) points of the pot's cross-section, counter-clockwise."""
    h, f = p.height_mm, p.floor_mm
    inner_base = s.base_corner + s.slope * f - s.wall_h  # the inside at the floor
    return [(0.0, 0.0), (s.base_corner, 0.0), (s.rim_half, h), (s.inner_rim, h), (inner_base, f), (0.0, f)]


def lid_profile(p: SnackPotParams, s: _Sizes) -> list[tuple[float, float]]:
    """The lid as it is printed: the disc on the bed (its top face down), the plug standing on it."""
    t, ph = p.lid_thickness_mm, p.plug_height_mm
    chamfer = min(CHAMFER_MM, p.plug_wall_mm / 2)
    return [
        (0.0, 0.0), (s.lid_half, 0.0), (s.lid_half, t),
        (s.plug_outer, t), (s.plug_outer_tip, t + ph - chamfer), (s.plug_outer_tip - chamfer / s.rho, t + ph),
        (s.plug_inner_tip, t + ph), (s.plug_inner, t), (0.0, t),
    ]


class SnackPotGenerator(Generator):
    id = "snack_pot"
    name = "Snack Pot"
    version = "0.1.0"
    Params = SnackPotParams
    # Vase mode would ignore the floor and the lid; turning the pair over or on its side makes no sense for two parts.
    skip_advice = ("vase_mode", "orientation")

    def build(self, params: SnackPotParams) -> trimesh.Trimesh:
        s = _sizes(params)
        around = points_around(params.segments, s.sides)
        pot = revolve(pot_profile(params, s), around, s.sides, s.softness)
        lid = revolve(lid_profile(params, s), around, s.sides, s.softness)
        if params.print_part == "pot":
            parts = [pot]
        elif params.print_part == "lid":
            parts = [lid]
        else:
            parts = [pot, lid]

        # Along the longer free side of the print box (X for wide, Y for tall), centred on the middle of the bed.
        box = safe_size(params.build_volume)
        axis = 0 if box[0] >= box[1] else 1
        cross = 1 - axis
        cursor = 0.0
        for part in parts:
            lo, hi = part.bounds[0], part.bounds[1]
            shift = np.zeros(3)
            shift[axis] = cursor - lo[axis]
            shift[cross] = -(lo[cross] + hi[cross]) / 2
            part.apply_translation(shift)
            cursor += (hi[axis] - lo[axis]) + params.layout_gap_mm
        mesh = trimesh.util.concatenate(parts)
        centre = (mesh.bounds[0] + mesh.bounds[1]) / 2
        mesh.apply_translation([-centre[0] if axis == 0 else 0.0, -centre[1] if axis == 1 else 0.0, 0.0])
        return mesh


GENERATOR = SnackPotGenerator()
