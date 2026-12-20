"""Vase Maker v0.5: a hollow vase (surface of revolution) with a choice of profile (or your own curve),
cross-section and surface effects (ribs, flutes, waves, twist), for the whole vase or part by part.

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

Parts: with `profile=custom` and `style_mode=parts`, every stretch of the curve between two control
points is a part with its own cross-section, ribs, flutes, waves and twist (`parts`, one entry per part).
Each part's look is worked out over the whole height as above (R_k), and the parts are cross-faded with
smoothstep weights w_k(t) that change over `part_blend_mm` around each boundary:

    R(z, th) = sum_k w_k(t) * R_k(z, th)        (w_k >= 0, sum = 1)

A part's `twist_deg` is the twist over that part and adds to the twist of the parts below it, so
ribs of the same count carry on across a boundary. Ripples of a part are counted over that part.
With one part (style_mode=whole) nothing is blended and the result is the same as before.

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
# The surface settings a part can have of its own (the same names as the whole-vase settings).
STYLE_FIELDS = (
    "cross_section", "corner_radius_mm", "ribs", "rib_depth_mm", "twist_deg",
    "flutes", "flute_depth_mm", "wave_amplitude_mm", "wave_count", "wave_phase_deg",
)
CrossSection = Literal[
    "round", "3 sides", "4 sides", "5 sides", "6 sides", "7 sides", "8 sides",
    "9 sides", "10 sides", "11 sides", "12 sides",
]
MIN_BLEND_MM = 2.0
MIN_POINT_GAP = 0.03  # smallest height difference between two profile points (fraction of the height)
MIN_POINT_RADIUS_MM = 10

# One control point of the custom profile: (height as a fraction of the vase 0..1, radius in mm).
ProfilePoint = tuple[
    Annotated[float, Field(ge=0, le=1)],
    Annotated[float, Field(ge=MIN_POINT_RADIUS_MM, le=ENVELOPE_XY_MM / 2)],
]


class PartStyle(BaseModel):
    """The surface of one part of a custom vase. Same settings (and limits) as the whole-vase ones;
    generators/vase/tests/test_vase_parts.py checks that they stay in step."""

    cross_section: CrossSection = Field("round", description="Round, or a polygon whose corners sit at the profile radius")
    corner_radius_mm: float = Field(3.0, ge=0, le=30, description="Rounds the polygon corners (ignored when round)")
    ribs: int = Field(0, ge=0, le=24, description="Number of vertical ribs (0 = smooth)")
    rib_depth_mm: float = Field(2.0, ge=0, le=8, description="Rib peak-to-valley depth")
    twist_deg: float = Field(0, ge=-360, le=360, description="Twist over this part (polygon corners, ribs and flutes)")
    flutes: int = Field(0, ge=0, le=36, description="Number of vertical grooves cut into the wall (0 = none)")
    flute_depth_mm: float = Field(2.0, ge=0, le=6, description="How deep the grooves are cut")
    wave_amplitude_mm: float = Field(0, ge=0, le=5, description="Height of the horizontal ripples (0 = none)")
    wave_count: int = Field(6, ge=1, le=20, description="Number of ripples over this part")
    wave_phase_deg: float = Field(0, ge=0, le=360, description="Where the ripples start (shifts them up or down)")


# Whole-vase settings are shown for the built-in profiles, and for a custom one while style_mode is "whole".
_WHOLE_STYLE_SHOW = {"show_when": [{"profile": BUILT_IN_PROFILES}, {"style_mode": ["whole"]}]}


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
    style_mode: Literal["whole", "parts"] = Field(
        "whole",
        description="Custom profile: one set of surface settings for the whole vase, or a separate set for each part between the points",
        json_schema_extra={"show_when": {"profile": ["custom"]}},
    )
    parts: list[PartStyle] = Field(
        [PartStyle() for _ in range(4)],
        min_length=3,
        max_length=7,
        description="Surface settings of each part between two profile points",
        json_schema_extra={
            "widget": "part_styles",
            "curve_key": "profile_points",
            "show_when": {"profile": ["custom"], "style_mode": ["parts"]},
        },
    )
    part_blend_mm: float = Field(
        10, ge=MIN_BLEND_MM, le=40,
        description="How far one part's look fades into the next (centred on each boundary)",
        json_schema_extra={"show_when": {"profile": ["custom"], "style_mode": ["parts"]}},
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
    cross_section: CrossSection = Field(
        "round", description="Round, or a polygon whose corners sit at the profile radius", json_schema_extra=_WHOLE_STYLE_SHOW
    )
    corner_radius_mm: float = Field(
        3.0, ge=0, le=30, description="Rounds the polygon corners (ignored when round)", json_schema_extra=_WHOLE_STYLE_SHOW
    )
    bulge_mm: float = Field(
        12, ge=-15, le=30, description="Extra radius at mid-height (negative = waist)",
        json_schema_extra={"show_when": {"profile": BUILT_IN_PROFILES}},
    )
    wall_mm: float = Field(1.6, ge=0.8, le=6, description="Wall thickness")
    floor_mm: float = Field(3.0, ge=1.2, le=15, description="Floor thickness")
    ribs: int = Field(0, ge=0, le=24, description="Number of vertical ribs (0 = smooth)", json_schema_extra=_WHOLE_STYLE_SHOW)
    rib_depth_mm: float = Field(2.0, ge=0, le=8, description="Rib peak-to-valley depth", json_schema_extra=_WHOLE_STYLE_SHOW)
    twist_deg: float = Field(
        0, ge=-360, le=360, description="Total twist over the height (polygon corners, ribs and flutes)",
        json_schema_extra=_WHOLE_STYLE_SHOW,
    )
    flutes: int = Field(
        0, ge=0, le=36, description="Number of vertical grooves cut into the wall (0 = none)", json_schema_extra=_WHOLE_STYLE_SHOW
    )
    flute_depth_mm: float = Field(
        2.0, ge=0, le=6, description="How deep the grooves are cut", json_schema_extra=_WHOLE_STYLE_SHOW
    )
    wave_amplitude_mm: float = Field(
        0, ge=0, le=5, description="Height of the horizontal ripples (0 = none)", json_schema_extra=_WHOLE_STYLE_SHOW
    )
    wave_count: int = Field(
        6, ge=1, le=20, description="Number of ripples over the height", json_schema_extra=_WHOLE_STYLE_SHOW
    )
    wave_phase_deg: float = Field(
        0, ge=0, le=360, description="Where the ripples start (shifts them up or down)", json_schema_extra=_WHOLE_STYLE_SHOW
    )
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
    def _parts_must_match_the_points(self):
        if self.profile == "custom" and self.style_mode == "parts" and len(self.parts) != len(self.profile_points) - 1:
            raise ValueError(
                f"A vase styled part by part needs one set of surface settings for each part: "
                f"{len(self.profile_points)} points make {len(self.profile_points) - 1} parts, but {len(self.parts)} were given."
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
        widest = 2 * _widest_bound(self, t).max()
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


def _sides(style) -> int:
    """0 for a round cross-section, otherwise the number of polygon sides. `style` is the vase or one of its parts."""
    return 0 if style.cross_section == "round" else int(style.cross_section.split()[0])


def _wave_term(style, s: np.ndarray) -> np.ndarray:
    """Ripples; `s` runs 0..1 over the part the ripples belong to (the whole height for a whole-vase style)."""
    if not style.wave_amplitude_mm:
        return 0.0 * s
    return style.wave_amplitude_mm * np.sin(2 * np.pi * style.wave_count * s + np.radians(style.wave_phase_deg))


def _layout(p: VaseParams) -> list[tuple[float, float, object, float]]:
    """(t0, t1, style, twist below in radians) for every part. A whole vase is one part, styled by the vase itself."""
    if p.profile == "custom" and p.style_mode == "parts":
        heights = [q[0] for q in p.profile_points]
        layout, below = [], 0.0
        for t0, t1, style in zip(heights, heights[1:], p.parts):
            layout.append((t0, t1, style, below))
            below += math.radians(style.twist_deg)
        return layout
    return [(0.0, 1.0, p, 0.0)]


def _weights(p: VaseParams, layout: list, t: np.ndarray) -> list[np.ndarray]:
    """How much of each part's look is at height t: smoothstep fades of `part_blend_mm` around every boundary.

    The fades never overlap (each is at most half of the shorter part next to it), so every weight is
    between 0 and 1 and they add up to 1 everywhere."""
    steps = []
    for (a0, a1, *_), (b0, b1, *_) in zip(layout, layout[1:]):
        half = min(p.part_blend_mm / 2 / p.height_mm, 0.5 * (a1 - a0), 0.5 * (b1 - b0))
        steps.append(_smoothstep((t - (a1 - half)) / (2 * half)))
    weights, below = [], 1.0
    for step in steps:
        weights.append(below - step)
        below = step
    weights.append(below)
    return weights


def _part_radius(p: VaseParams, part, t: np.ndarray, theta: np.ndarray) -> np.ndarray:
    """Radius at (t, theta) as if `part`'s look ran the whole height."""
    t0, t1, style, below = part
    s = (t - t0) / (t1 - t0)  # 0..1 over the part
    phase = theta + np.radians(style.twist_deg) * s + below
    radius = _profile(p, t) + _wave_term(style, s)
    if sides := _sides(style):
        radius = _polygon_radius(radius, phase, sides, style.corner_radius_mm)
    if style.ribs:
        radius = radius + 0.5 * style.rib_depth_mm * np.sin(style.ribs * phase)
    if style.flutes:
        # round-bottomed grooves with flat lands in between (half of each period is groove)
        groove = _smoothstep(((1 + np.cos(style.flutes * phase)) / 2 - 0.5) / 0.5)
        radius = radius - style.flute_depth_mm * groove
    return radius + 0.0 * theta + 0.0 * t


def _widest_bound(p: VaseParams, t: np.ndarray) -> np.ndarray:
    """Upper bound of the outer radius at height t: profile plus ripples plus half the rib depth (blended over the parts)."""
    layout = _layout(p)
    bounds = [
        _profile(p, t) + _wave_term(style, (t - t0) / (t1 - t0)) + (style.rib_depth_mm / 2 if style.ribs else 0)
        for t0, t1, style, _ in layout
    ]
    if len(layout) == 1:
        return bounds[0]
    return sum(w * b for w, b in zip(_weights(p, layout, t), bounds))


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
    layout = _layout(p)
    if len(layout) == 1:
        return _part_radius(p, layout[0], t, theta)
    weights = _weights(p, layout, t)
    return sum(w * _part_radius(p, part, t, theta) for w, part in zip(weights, layout))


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
    layout = _layout(p)
    around = max([p.segments] + [8 * style.flutes for _, _, style, _ in layout])
    if sides := {_sides(style) for _, _, style, _ in layout} - {0}:
        step = math.lcm(*sides)
        if step > 240:  # unlikely mix: do the best for the largest polygon
            step = max(sides)
        around = math.ceil(around / step) * step  # a mesh point on every polygon corner
    rows = p.rings
    for t0, t1, style, _ in layout:
        if style.wave_amplitude_mm:
            rows = max(rows, math.ceil(12 * style.wave_count / (t1 - t0)))  # 12 rows per ripple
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
    version = "0.5.0"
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
