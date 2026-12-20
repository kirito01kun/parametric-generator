"""Vase Maker v0.4: a hollow vase (surface of revolution) with a choice of profile (or your own curve),
cross-section and surface effects (ribs, flutes, waves, twist).

Outer radius at height z (t = z / height) and angle theta:

    base      = profile(t) + wave_amplitude * sin(2 pi * wave_count * t + wave_phase)
    shape     = base                                   (round cross-section)
              = polygon(base, theta + twist * t)       (N sides, `base` is the corner radius)
    R(z, th)  = shape + 0.5 * rib_depth * sin(ribs * (th + twist * t))
                      - flute_depth * groove(flutes * (th + twist * t))

The inside is the outer surface moved inward by wall_mm measured square to the wall (so slanted
walls, rib flanks, flat polygon faces and ripples keep their thickness), with a solid floor of floor_mm.
Twist turns everything that is not round: polygon corners, ribs and flutes.

Profiles (all use base/neck radius, some use bulge_mm):
    bulb       smooth base-to-neck curve plus a bulge at mid-height (the v0 shape)
    cylinder   straight sides at the base radius (neck and bulge ignored)
    tapered    straight cone from base radius to neck radius (bulge ignored)
    amphora    like bulb, but the belly sits a little below mid-height (about 40%)
    bottle     full-width body, then a gentle shoulder up to the neck (bulge ignored)
    hourglass  base to neck with a waist at mid-height; the waist depth is |bulge_mm|
    custom     your own curve: 4 to 8 control points (height as a fraction 0..1 of the vase, radius in mm)
               joined by a smooth monotone cubic (core/parametric_generator/curves.py). The first point
               is at the base (0), the last at the top (1). base/neck radius and bulge are ignored.

Cross-sections: "round", or a regular polygon with 3 to 12 sides. The profile radius is the radius
of the polygon's corners (so a polygon is never wider than the round vase with the same radii) and
corner_radius_mm rounds the corners. One corner sits on the +X axis.

Resolution floors: whatever `segments` and `rings` say, the mesh gets at least 8 points per flute,
a point on every polygon corner and 12 rows per ripple, so these effects never alias.
"""
from __future__ import annotations

import math
from typing import Annotated, Literal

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
from parametric_generator.curves import pchip

BUILT_IN_PROFILES = ["bulb", "cylinder", "tapered", "amphora", "bottle", "hourglass"]
MIN_POINT_GAP = 0.03  # smallest height difference between two profile points (fraction of the height)
MIN_POINT_RADIUS_MM = 10

# One control point of the custom profile: (height as a fraction of the vase 0..1, radius in mm).
ProfilePoint = tuple[
    Annotated[float, Field(ge=0, le=1)],
    Annotated[float, Field(ge=MIN_POINT_RADIUS_MM, le=ENVELOPE_XY_MM / 2)],
]


class VaseParams(BaseModel):
    build_volume: Literal[tuple(BUILD_VOLUMES_MM)] = Field(  # type: ignore[valid-type]  # names come from config/printers.json
        "tall",
        description="Print box the vase must fit: " + ", ".join(describe(n) for n in BUILD_VOLUMES_MM),
    )
    profile: Literal["bulb", "cylinder", "tapered", "amphora", "bottle", "hourglass", "custom"] = Field(
        "bulb", description="Overall silhouette (custom: draw the curve yourself)"
    )
    profile_points: list[ProfilePoint] = Field(
        [(0, 35), (0.25, 41.5), (0.5, 40.5), (0.75, 32.5), (1, 22)],
        min_length=4,
        max_length=8,
        description="Profile curve: drag the points (height from base to top, radius in mm)",
        json_schema_extra={
            "widget": "profile_curve",
            "limit_axis": "radius",
            "scale_key": "height_mm",
            "show_when": {"profile": ["custom"]},
        },
    )
    height_mm: float = Field(
        80, ge=40, le=ENVELOPE_HEIGHT_MM, description="Overall height", json_schema_extra={"limit_axis": "z"}
    )
    base_radius_mm: float = Field(
        35, ge=15, le=ENVELOPE_XY_MM / 2, description="Radius at the bottom",
        json_schema_extra={"limit_axis": "radius", "show_when": {"profile": BUILT_IN_PROFILES}},
    )
    neck_radius_mm: float = Field(
        22, ge=10, le=ENVELOPE_XY_MM / 2, description="Radius at the top",
        json_schema_extra={"limit_axis": "radius", "show_when": {"profile": BUILT_IN_PROFILES}},
    )
    cross_section: Literal[
        "round", "3 sides", "4 sides", "5 sides", "6 sides", "7 sides", "8 sides",
        "9 sides", "10 sides", "11 sides", "12 sides",
    ] = Field("round", description="Round, or a polygon whose corners sit at the profile radius")
    corner_radius_mm: float = Field(
        3.0, ge=0, le=30, description="Rounds the polygon corners (ignored when round)"
    )
    bulge_mm: float = Field(
        12, ge=-15, le=30, description="Extra radius at mid-height (negative = waist)",
        json_schema_extra={"show_when": {"profile": BUILT_IN_PROFILES}},
    )
    wall_mm: float = Field(1.6, ge=0.8, le=6, description="Wall thickness")
    floor_mm: float = Field(3.0, ge=1.2, le=15, description="Floor thickness")
    ribs: int = Field(0, ge=0, le=24, description="Number of vertical ribs (0 = smooth)")
    rib_depth_mm: float = Field(2.0, ge=0, le=8, description="Rib peak-to-valley depth")
    twist_deg: float = Field(
        0, ge=-360, le=360, description="Total twist over the height (polygon corners, ribs and flutes)"
    )
    flutes: int = Field(0, ge=0, le=36, description="Number of vertical grooves cut into the wall (0 = none)")
    flute_depth_mm: float = Field(2.0, ge=0, le=6, description="How deep the grooves are cut")
    wave_amplitude_mm: float = Field(0, ge=0, le=5, description="Height of the horizontal ripples (0 = none)")
    wave_count: int = Field(6, ge=1, le=20, description="Number of ripples over the height")
    wave_phase_deg: float = Field(0, ge=0, le=360, description="Where the ripples start (shifts them up or down)")
    segments: int = Field(96, ge=24, le=360, description="Points around the circumference")
    rings: int = Field(80, ge=20, le=400, description="Rows along the height")

    @model_validator(mode="after")
    def _curve_must_be_valid(self):
        heights = [q[0] for q in self.profile_points]
        if heights[0] != 0 or heights[-1] != 1:
            raise ValueError("The profile curve must start at the base (height 0) and end at the top (height 1).")
        if min(b - a for a, b in zip(heights, heights[1:])) < MIN_POINT_GAP - 1e-9:
            raise ValueError(
                f"Profile points are too close together or out of order: keep at least {MIN_POINT_GAP * 100:g}% "
                "of the height between neighbours."
            )
        return self

    @model_validator(mode="after")
    def _walls_must_fit(self):
        box = safe_size(self.build_volume)
        max_across = min(box[:2])
        if self.height_mm > box[2]:
            raise ValueError(
                f"Too tall: {self.height_mm:g} mm is over the safe maximum of {box[2]:g} mm for the "
                f"{describe(self.build_volume)} print box. Lower the height or choose another build volume."
            )
        t = np.linspace(0, 1, 200)[:, None]
        # corners, ripple crests and rib crests are the widest points (flutes only cut inwards)
        widest = 2 * (_base_radius(self, t) + (self.rib_depth_mm / 2 if self.ribs else 0)).max()
        if widest > max_across - 0.5:
            raise ValueError(
                f"Too wide: the vase would be {widest:.1f} mm across; the safe maximum is "
                f"{max_across:g} mm for the {describe(self.build_volume)} print box. "
                "Reduce the radii, bulge, ripples or rib depth, or choose another build volume."
            )
        theta = np.linspace(0, 2 * np.pi, 120, endpoint=False)[None, :]
        smallest = (_outer_radius(self, t, theta) - self.wall_mm * _wall_factor(self, t, theta)).min()
        if smallest < 1.0:
            raise ValueError(
                f"Too narrow: a {self.wall_mm} mm wall leaves an inside radius of only {smallest:.1f} mm "
                f"(needs 1 mm). Increase radii or reduce wall, bulge, flutes, ripples or rib depth."
            )
        return self


def _smoothstep(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def _profile(p: VaseParams, t: np.ndarray) -> np.ndarray:
    if p.profile == "custom":
        heights, radii = zip(*p.profile_points)
        return pchip(heights, radii, t)
    base, neck, bulge = p.base_radius_mm, p.neck_radius_mm, p.bulge_mm
    smooth = _smoothstep(t)
    if p.profile == "cylinder":
        return base + 0 * t
    if p.profile == "tapered":
        return base + (neck - base) * t
    if p.profile == "amphora":
        return base + (neck - base) * smooth + bulge * np.sin(np.pi * t ** 0.8)
    if p.profile == "bottle":
        return base + (neck - base) * _smoothstep((t - 0.5) / 0.4)
    if p.profile == "hourglass":
        return base + (neck - base) * smooth - abs(bulge) * np.sin(np.pi * t)
    return base + (neck - base) * smooth + bulge * np.sin(np.pi * t)  # bulb


def _sides(p: VaseParams) -> int:
    """0 for a round vase, otherwise the number of polygon sides."""
    return 0 if p.cross_section == "round" else int(p.cross_section.split()[0])


def _wave_term(p: VaseParams, t: np.ndarray) -> np.ndarray:
    if not p.wave_amplitude_mm:
        return 0.0 * t
    return p.wave_amplitude_mm * np.sin(2 * np.pi * p.wave_count * t + np.radians(p.wave_phase_deg))


def _base_radius(p: VaseParams, t: np.ndarray) -> np.ndarray:
    """Profile plus ripples: the corner radius of a polygon, the radius of a round vase."""
    return _profile(p, t) + _wave_term(p, t)


def _polygon_radius(corner: np.ndarray, phase: np.ndarray, sides: int, rounding_mm: float) -> np.ndarray:
    """Distance from the axis to the edge of a regular polygon, along direction `phase`.

    `corner` is the distance to the corners; one corner lies at phase 0. Rounded corners are the
    polygon pulled in by the rounding radius and pushed out again with circular arcs, so the
    outline has no kinks (and no sharp ridges for the printer). Works on arrays.
    """
    half = math.pi / sides
    phi = np.mod(phase, 2 * half) - half            # angle from the middle of the nearest side
    apothem = corner * math.cos(half)               # distance from the axis to the middle of a side
    rho = np.minimum(rounding_mm, 0.999 * apothem)  # a rounding of one apothem would be a circle
    inner = apothem - rho                           # same polygon pulled in by rho
    centre = inner / math.cos(half)                 # arc centres sit on the pulled-in corners
    on_flat = np.abs(np.tan(phi)) * apothem <= inner * math.tan(half)
    r_flat = apothem / np.cos(phi)
    psi = half - np.abs(phi)                        # angle from the nearest corner
    r_arc = centre * np.cos(psi) + np.sqrt(np.maximum(rho ** 2 - (centre * np.sin(psi)) ** 2, 0.0))
    return np.where(on_flat, r_flat, r_arc)


def _outer_radius(p: VaseParams, t: np.ndarray, theta: np.ndarray) -> np.ndarray:
    phase = theta + np.radians(p.twist_deg) * t
    radius = _base_radius(p, t)
    if sides := _sides(p):
        radius = _polygon_radius(radius, phase, sides, p.corner_radius_mm)
    if p.ribs:
        radius = radius + 0.5 * p.rib_depth_mm * np.sin(p.ribs * phase)
    if p.flutes:
        # round-bottomed grooves with flat lands in between (half of each period is groove)
        groove = _smoothstep(((1 + np.cos(p.flutes * phase)) / 2 - 0.5) / 0.5)
        radius = radius - p.flute_depth_mm * groove
    return radius + 0.0 * theta + 0.0 * t


def _wall_factor(p: VaseParams, t: np.ndarray, theta: np.ndarray) -> np.ndarray:
    """sqrt(1 + gradient^2) of the outer radius: how much further to move inward (radially) so the
    wall is wall_mm thick square to its surface, on slanted walls, rib flanks, flat polygon sides
    and ripples. Capped at 3.

    The slope around the vase is taken from both sides and the steeper one wins, so a sharp
    polygon corner (where the two sides disagree) is treated like the flats next to it."""
    ht, hth = 1e-4, 2e-4
    t1, t0 = np.clip(t + ht, 0, 1), np.clip(t - ht, 0, 1)
    here = _outer_radius(p, t, theta)
    dz = (_outer_radius(p, t1, theta) - _outer_radius(p, t0, theta)) / ((t1 - t0) * p.height_mm)
    ahead = np.abs(_outer_radius(p, t, theta + hth) - here)
    behind = np.abs(here - _outer_radius(p, t, theta - hth))
    around = np.maximum(ahead, behind) / hth / here
    return np.minimum(np.sqrt(1 + dz ** 2 + around ** 2), 3.0)


def _resolution(p: VaseParams) -> tuple[int, int]:
    """(points around, rows along): the requested resolution, raised where an effect needs more."""
    around = max(p.segments, 8 * p.flutes)
    if sides := _sides(p):
        around = math.ceil(around / sides) * sides  # a mesh point on every polygon corner
    rows = max(p.rings, 12 * p.wave_count) if p.wave_amplitude_mm else p.rings
    return around, rows


def _surface(p: VaseParams, z: np.ndarray, theta: np.ndarray, inset: float) -> np.ndarray:
    """Ring points, shape (len(z), len(theta), 3)."""
    t = (z / p.height_mm)[:, None]
    th = theta[None, :]
    radius = _outer_radius(p, t, th)
    if inset:
        radius = radius - inset * _wall_factor(p, t, th)
    x = radius * np.cos(theta)[None, :]
    y = radius * np.sin(theta)[None, :]
    zz = np.broadcast_to(z[:, None], x.shape)
    return np.stack([x, y, zz], axis=-1)


def _band(lower: np.ndarray, upper: np.ndarray, n: int, outward: bool) -> list:
    """Triangles joining two rings of n point indices (lower row, upper row)."""
    i1 = np.roll(np.arange(n), -1)
    a0, a1, b0, b1 = lower, lower[i1], upper, upper[i1]
    if outward:
        return list(zip(a0, a1, b1)) + list(zip(a0, b1, b0))
    return list(zip(a0, b1, a1)) + list(zip(a0, b0, b1))


class VaseGenerator(Generator):
    id = "vase"
    name = "Vase Maker"
    version = "0.4.0"
    Params = VaseParams

    def build(self, params: VaseParams) -> trimesh.Trimesh:
        p = params
        n, rings = _resolution(p)
        rows = rings + 1
        theta = np.linspace(0, 2 * np.pi, n, endpoint=False)
        z_out = np.linspace(0, p.height_mm, rows)
        z_in = np.linspace(p.floor_mm, p.height_mm, rows)

        outer = _surface(p, z_out, theta, 0.0).reshape(-1, 3)
        inner = _surface(p, z_in, theta, p.wall_mm).reshape(-1, 3)
        centres = np.array([[0, 0, 0], [0, 0, p.floor_mm]], dtype=float)
        vertices = np.vstack([outer, inner, centres])

        inner_off = len(outer)
        c_bottom, c_floor = len(outer) + len(inner), len(outer) + len(inner) + 1
        idx = np.arange(n)
        out_row = lambda k: k * n + idx            # noqa: E731
        in_row = lambda k: inner_off + k * n + idx  # noqa: E731

        faces: list = []
        for k in range(rows - 1):
            faces += _band(out_row(k), out_row(k + 1), n, outward=True)
            faces += _band(in_row(k), in_row(k + 1), n, outward=False)
        nxt = np.roll(idx, -1)
        faces += [(c_bottom, out_row(0)[i1], out_row(0)[i]) for i, i1 in zip(idx, nxt)]   # bottom, faces down
        faces += [(c_floor, in_row(0)[i], in_row(0)[i1]) for i, i1 in zip(idx, nxt)]      # floor, faces up
        top_o, top_i = out_row(rows - 1), in_row(rows - 1)                                 # lip, faces up
        faces += [(top_o[i], top_o[i1], top_i[i1]) for i, i1 in zip(idx, nxt)]
        faces += [(top_o[i], top_i[i1], top_i[i]) for i, i1 in zip(idx, nxt)]

        mesh = trimesh.Trimesh(vertices=vertices, faces=np.array(faces), process=False)
        trimesh.repair.fix_normals(mesh)
        return mesh


GENERATOR = VaseGenerator()
