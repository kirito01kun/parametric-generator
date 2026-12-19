"""Vase Maker v0: a hollow vase (surface of revolution) with optional ribs and twist.

Outer radius at height z and angle theta:
    R(z, theta) = profile(t) + 0.5 * rib_depth * sin(ribs * (theta + twist * t)),   t = z / height
The inside is the outer surface moved inward by wall_mm (a radial offset, good for gentle ribs),
with a solid floor of floor_mm. Twist only shows when ribs > 0.
"""
from __future__ import annotations

import numpy as np
import trimesh
from pydantic import BaseModel, Field, model_validator

from parametric_generator.contract import Generator


class VaseParams(BaseModel):
    height_mm: float = Field(150, ge=40, le=250, description="Overall height")
    base_radius_mm: float = Field(35, ge=15, le=100, description="Radius at the bottom")
    neck_radius_mm: float = Field(22, ge=10, le=100, description="Radius at the top")
    bulge_mm: float = Field(12, ge=-15, le=40, description="Extra radius at mid-height (negative = waist)")
    wall_mm: float = Field(1.6, ge=0.8, le=6, description="Wall thickness")
    floor_mm: float = Field(3.0, ge=1.2, le=15, description="Floor thickness")
    ribs: int = Field(0, ge=0, le=24, description="Number of vertical ribs (0 = smooth)")
    rib_depth_mm: float = Field(2.0, ge=0, le=8, description="Rib peak-to-valley depth")
    twist_deg: float = Field(0, ge=-360, le=360, description="Total twist of the ribs over the height")
    segments: int = Field(96, ge=24, le=360, description="Points around the circumference")
    rings: int = Field(80, ge=20, le=400, description="Rows along the height")

    @model_validator(mode="after")
    def _walls_must_fit(self):
        t = np.linspace(0, 1, 200)
        smallest = _profile(self, t).min() - self.rib_depth_mm / 2
        if smallest - self.wall_mm < 1.0:
            raise ValueError(
                f"Too narrow: smallest radius {smallest:.1f} mm leaves less than 1 mm inside a "
                f"{self.wall_mm} mm wall. Increase radii or reduce wall, bulge or rib depth."
            )
        return self


def _profile(p: VaseParams, t: np.ndarray) -> np.ndarray:
    smooth = t * t * (3 - 2 * t)
    return p.base_radius_mm + (p.neck_radius_mm - p.base_radius_mm) * smooth + p.bulge_mm * np.sin(np.pi * t)


def _surface(p: VaseParams, z: np.ndarray, theta: np.ndarray, inset: float) -> np.ndarray:
    """Ring points, shape (len(z), len(theta), 3)."""
    t = (z / p.height_mm)[:, None]
    radius = _profile(p, t) - inset
    if p.ribs:
        radius = radius + 0.5 * p.rib_depth_mm * np.sin(p.ribs * (theta[None, :] + np.radians(p.twist_deg) * t))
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
    version = "0.1.0"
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
