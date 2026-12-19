"""Vase Maker v0.2: a hollow vase (surface of revolution) with a choice of profile, ribs and twist.

Outer radius at height z and angle theta:
    R(z, theta) = profile(t) + 0.5 * rib_depth * sin(ribs * (theta + twist * t)),   t = z / height
The inside is the outer surface moved inward by wall_mm measured square to the wall (so slanted
walls keep their thickness; ribs are ignored for this), with a solid floor of floor_mm.
Twist only shows when ribs > 0.

Profiles (all use base/neck radius, some use bulge_mm):
    bulb       smooth base-to-neck curve plus a bulge at mid-height (the v0 shape)
    cylinder   straight sides at the base radius (neck and bulge ignored)
    tapered    straight cone from base radius to neck radius (bulge ignored)
    amphora    like bulb, but the belly sits a little below mid-height (about 40%)
    bottle     full-width body, then a gentle shoulder up to the neck (bulge ignored)
    hourglass  base to neck with a waist at mid-height; the waist depth is |bulge_mm|
"""
from __future__ import annotations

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


class VaseParams(BaseModel):
    build_volume: Literal["tall", "wide"] = Field(
        "tall",
        description="Print box the vase must fit: " + ", ".join(describe(n) for n in BUILD_VOLUMES_MM),
    )
    profile: Literal["bulb", "cylinder", "tapered", "amphora", "bottle", "hourglass"] = Field(
        "bulb", description="Overall silhouette"
    )
    height_mm: float = Field(
        80, ge=40, le=ENVELOPE_HEIGHT_MM, description="Overall height", json_schema_extra={"limit_axis": "z"}
    )
    base_radius_mm: float = Field(
        35, ge=15, le=ENVELOPE_XY_MM / 2, description="Radius at the bottom", json_schema_extra={"limit_axis": "radius"}
    )
    neck_radius_mm: float = Field(
        22, ge=10, le=ENVELOPE_XY_MM / 2, description="Radius at the top", json_schema_extra={"limit_axis": "radius"}
    )
    bulge_mm: float = Field(12, ge=-15, le=30, description="Extra radius at mid-height (negative = waist)")
    wall_mm: float = Field(1.6, ge=0.8, le=6, description="Wall thickness")
    floor_mm: float = Field(3.0, ge=1.2, le=15, description="Floor thickness")
    ribs: int = Field(0, ge=0, le=24, description="Number of vertical ribs (0 = smooth)")
    rib_depth_mm: float = Field(2.0, ge=0, le=8, description="Rib peak-to-valley depth")
    twist_deg: float = Field(0, ge=-360, le=360, description="Total twist of the ribs over the height")
    segments: int = Field(96, ge=24, le=360, description="Points around the circumference")
    rings: int = Field(80, ge=20, le=400, description="Rows along the height")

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
        widest = 2 * (_profile(self, t) + (self.rib_depth_mm / 2 if self.ribs else 0)).max()
        if widest > max_across - 0.5:
            raise ValueError(
                f"Too wide: the vase would be {widest:.1f} mm across; the safe maximum is "
                f"{max_across:g} mm for the {describe(self.build_volume)} print box. "
                "Reduce the radii, bulge or rib depth, or choose another build volume."
            )
        theta = np.linspace(0, 2 * np.pi, 120, endpoint=False)[None, :]
        smallest = (_outer_radius(self, t, theta) - self.wall_mm * _wall_factor(self, t, theta)).min()
        if smallest < 1.0:
            raise ValueError(
                f"Too narrow: a {self.wall_mm} mm wall leaves an inside radius of only {smallest:.1f} mm "
                f"(needs 1 mm). Increase radii or reduce wall, bulge or rib depth."
            )
        return self


def _smoothstep(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def _profile(p: VaseParams, t: np.ndarray) -> np.ndarray:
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


def _rib_term(p: VaseParams, t: np.ndarray, theta: np.ndarray) -> np.ndarray:
    if not p.ribs:
        return 0.0 * (t + theta)
    return 0.5 * p.rib_depth_mm * np.sin(p.ribs * (theta + np.radians(p.twist_deg) * t))


def _outer_radius(p: VaseParams, t: np.ndarray, theta: np.ndarray) -> np.ndarray:
    return _profile(p, t) + _rib_term(p, t, theta)


def _wall_factor(p: VaseParams, t: np.ndarray, theta: np.ndarray) -> np.ndarray:
    """sqrt(1 + gradient^2) of the outer radius: how much further to move inward (radially) so the
    wall is wall_mm thick square to its surface, on slanted walls and on rib flanks. Capped at 3."""
    h = 1e-4
    t1, t0 = np.clip(t + h, 0, 1), np.clip(t - h, 0, 1)
    dz = (_profile(p, t1) - _profile(p, t0)) / ((t1 - t0) * p.height_mm)
    around = 0.0 * theta
    if p.ribs:
        phase = p.ribs * (theta + np.radians(p.twist_deg) * t)
        slope = 0.5 * p.rib_depth_mm * p.ribs * np.cos(phase)
        dz = dz + slope * np.radians(p.twist_deg) / p.height_mm
        around = slope / _outer_radius(p, t, theta)
    return np.minimum(np.sqrt(1 + dz ** 2 + around ** 2), 3.0)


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
    version = "0.2.0"
    Params = VaseParams

    def build(self, params: VaseParams) -> trimesh.Trimesh:
        p = params
        n, rows = p.segments, p.rings + 1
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
