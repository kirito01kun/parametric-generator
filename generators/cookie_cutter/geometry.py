"""From a cookie outline to a cutter: a ring around the outline, a flange at the foot and a thinned cutting edge at the top.

The cookie is the inside of the ring, so its size is exactly the outline's. The ring is the outline grown outward by `wall`; its
inner face is vertical, and the outer face leans inward over the top `taper` mm until only `edge` is left (so nothing overhangs).
The flange is a wider ring on the bed. Each stretch is an extruded polygon and they are united into one closed mesh.
"""
from __future__ import annotations

import math

import trimesh
from shapely.geometry import Polygon

OUTLINE_TOLERANCE_MM = 0.02  # the outline is simplified by this much before it is grown
INSIDE_CORNER_MM = 0.8       # sharp notches in the outline are rounded by this much: a razor-thin notch would leave a wall thinner than the edge
TAPER_STEP_MM = 0.5          # the edge is cut in steps this tall (a step of 0.12 mm in width is below what a nozzle prints)
JOIN_RESOLUTION = 8          # segments per quarter turn on rounded outside corners


def _slab(polygon, z0: float, z1: float) -> trimesh.Trimesh:
    mesh = trimesh.creation.extrude_polygon(polygon, z1 - z0, engine="earcut")
    mesh.apply_translation((0, 0, z0))
    return mesh


def cutter_mesh(
    outline: Polygon,
    *,
    wall: float,
    edge: float,
    height: float,
    taper: float,
    flange: float,
    flange_height: float,
) -> trimesh.Trimesh:
    inner = outline.simplify(OUTLINE_TOLERANCE_MM)
    inner = inner.buffer(INSIDE_CORNER_MM, quad_segs=JOIN_RESOLUTION).buffer(-INSIDE_CORNER_MM, quad_segs=JOIN_RESOLUTION)

    def ring(width: float):
        return inner.buffer(width, join_style="round", quad_segs=JOIN_RESOLUTION).difference(inner)

    z_taper = height - taper
    parts = [_slab(ring(wall), min(flange_height, z_taper) * 0.5, z_taper)]  # overlaps the flange so the union is solid
    if flange > 0:
        parts.append(_slab(ring(wall + flange), 0.0, flange_height))
    else:
        parts[0] = _slab(ring(wall), 0.0, z_taper)
    steps = max(2, math.ceil(taper / TAPER_STEP_MM))
    for i in range(steps):
        z0 = z_taper + taper * i / steps
        z1 = z_taper + taper * (i + 1) / steps
        width = wall + (edge - wall) * (i + 1) / steps
        parts.append(_slab(ring(width), z0 - (1e-3 if i == 0 else 0.0), z1))
    mesh = trimesh.boolean.union(parts, engine="manifold")
    mesh.apply_translation((0, 0, -float(mesh.bounds[0][2])))
    return mesh
