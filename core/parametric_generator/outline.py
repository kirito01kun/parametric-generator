"""How winding an outline is: the number of full turns its contours make, averaged over the height.

A plain circle is 1 turn per loop (a square too: four quarter turns). A hollow vase has an outer and an inner
contour, so about 2. Ribs, flutes and twists add many small turns, and a toolhead that has to keep changing
direction cannot reach its top speed, which is why they print slowly. `estimate.py` uses this as one input
(`turn_penalty_s`), calibrated against real slices (docs/decisions/0012).

Measured from a few horizontal cuts through the mesh, with numpy only.
"""
from __future__ import annotations

import math
from collections import defaultdict

import numpy as np
import trimesh

LEVELS = 10          # cuts, spread evenly between 3 % and 97 % of the height
MARGIN = 0.03
_TOLERANCE = 1e-4    # mm: cut points closer than this are the same point


def _turns_at(mesh: trimesh.Trimesh, z: float) -> float:
    segments = trimesh.intersections.mesh_plane(mesh, [0, 0, 1], [0, 0, z])
    if len(segments) == 0:
        return 0.0
    key = lambda p: (round(p[0] / _TOLERANCE), round(p[1] / _TOLERANCE))  # noqa: E731
    neighbours: dict = defaultdict(list)
    position: dict = {}
    for a, b in segments[:, :, :2]:
        ka, kb = key(a), key(b)
        neighbours[ka].append(kb)
        neighbours[kb].append(ka)
        position[ka], position[kb] = a, b
    seen: set = set()
    turning = 0.0
    for start in neighbours:
        if start in seen:
            continue
        loop, previous, current = [start], None, start
        seen.add(start)
        while True:
            following = [k for k in neighbours[current] if k != previous and k not in seen]
            if not following:
                break
            previous, current = current, following[0]
            loop.append(current)
            seen.add(current)
        if len(loop) < 4:
            continue
        points = np.array([position[k] for k in loop])
        steps = np.diff(np.vstack([points, points[:1]]), axis=0)
        heading = np.arctan2(steps[:, 1], steps[:, 0])
        change = np.diff(np.concatenate([heading, heading[:1]]))
        turning += float(np.abs((change + math.pi) % (2 * math.pi) - math.pi).sum())
    return turning / (2 * math.pi)


def outline_turns(mesh: trimesh.Trimesh) -> float:
    """Mean number of full turns per layer (about 1 for a solid column, 2 for a hollow one, more with ribs)."""
    z0, z1 = float(mesh.bounds[0][2]), float(mesh.bounds[1][2])
    height = z1 - z0
    if height <= 0:
        return 1.0
    levels = np.linspace(z0 + MARGIN * height, z1 - MARGIN * height, LEVELS)
    values = [v for v in (_turns_at(mesh, float(z)) for z in levels) if v > 0]
    return float(np.mean(values)) if values else 1.0
