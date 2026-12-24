"""SCRATCH PROTOTYPE, not used by the app and not a generator (there is no `generator.py` here, so the registry ignores this folder).

It proves that a cookie cutter can be made from a 2D outline with the libraries the project would add, and produced the numbers in
`../README.md`. The real generator should be written from the brief, with tests, not by growing this file.

    pip install shapely mapbox-earcut manifold3d
    python generators/cookie_cutter/notes/outline_to_cutter_prototype.py        # writes out/prototype-<shape>.stl

Geometry: the cookie is the inside of a ring. The ring is the outline grown outward by the wall; the top tapers to a cutting edge on the outer face
(so the inner face stays vertical and nothing overhangs); a flange around the foot gives something to press on. Each stretch is an extruded polygon
and the stretches are united with manifold3d (the taper is made of 0.2 mm steps, which is one printed layer each, but makes many triangles).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "core"), str(ROOT)]

import numpy as np  # noqa: E402
import trimesh  # noqa: E402
from shapely import affinity  # noqa: E402
from shapely.geometry import Polygon  # noqa: E402


def heart(n: int = 240) -> Polygon:
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return Polygon(np.c_[16 * np.sin(t) ** 3, 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)])


def star(points: int = 5, outer: float = 1.0, inner: float = 0.45) -> Polygon:
    return Polygon([(r * math.sin(math.pi * i / points), r * math.cos(math.pi * i / points))
                    for i in range(2 * points) for r in [outer if i % 2 == 0 else inner]])


def flower(petals: int = 8, radius: float = 1.0, depth: float = 0.22, n: int = 720) -> Polygon:
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    rad = radius * (1 - depth + depth * np.abs(np.cos(petals * t / 2)))
    return Polygon(np.c_[rad * np.cos(t), rad * np.sin(t)])


def fit(outline: Polygon, size_mm: float) -> Polygon:
    """Scale so the longest side is `size_mm` and centre on the origin."""
    x0, y0, x1, y1 = outline.bounds
    k = size_mm / max(x1 - x0, y1 - y0)
    scaled = affinity.scale(outline, k, k, origin=(0, 0))
    x0, y0, x1, y1 = scaled.bounds
    return affinity.translate(scaled, -(x0 + x1) / 2, -(y0 + y1) / 2)


def _slab(polygon, z0: float, z1: float) -> trimesh.Trimesh:
    mesh = trimesh.creation.extrude_polygon(polygon, z1 - z0, engine="earcut")
    mesh.apply_translation((0, 0, z0))
    return mesh


def cutter(outline: Polygon, wall=1.2, edge=0.6, height=16.0, flange_w=4.0, flange_h=1.6, taper_h=2.0, step=0.2) -> trimesh.Trimesh:
    def ring(w: float):
        return outline.buffer(w, join_style="round", resolution=16).difference(outline)

    parts = [_slab(outline.buffer(wall + flange_w, join_style="round", resolution=16).difference(outline), 0, flange_h)]
    z_taper = height - taper_h
    parts.append(_slab(ring(wall), flange_h * 0.5, z_taper))  # overlaps the flange so the union is solid
    steps = int(round(taper_h / step))
    for i in range(steps):
        w = wall + (edge - wall) * (i + 1) / steps
        z0 = z_taper + i * step
        parts.append(_slab(ring(w), z0 - 1e-3 if i == 0 else z0, z0 + step))
    return trimesh.boolean.union(parts, engine="manifold")


if __name__ == "__main__":
    from parametric_generator.report import check

    out = ROOT / "out"
    out.mkdir(exist_ok=True)
    for name, shape in (("heart", heart()), ("star", star()), ("flower", flower())):
        mesh = cutter(fit(shape, 70))
        report = check(mesh)
        path = out / f"prototype-{name}.stl"
        mesh.export(path)
        print(f"{name}: {len(mesh.faces)} triangles, checks: {report.summary()}, wrote {path}")
