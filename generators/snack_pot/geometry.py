"""Shapes of revolution with a polygon option, for the snack pot (see generator.py).

Everything here is plain geometry: no parameters of the generator, no I/O.

    shape_factor(sides, softness, theta)   how far the outline is from the centre at angle theta, for circumradius 1
    revolve(profile, around, sides, softness)   a closed solid from a (radius, height) profile

A solid is described by its profile: a closed loop of (r, z) points, listed counter-clockwise in the (r, z) half-plane
(so the material is on the left as you walk along it). The profile is turned around the Z axis; at every angle theta the radius is
multiplied by shape_factor(theta), which is 1 for a round solid and the polygon's outline for a polygonal one. Points at r = 0 lie
on the axis and become one vertex each, so no triangle has zero area.
"""
from __future__ import annotations

import numpy as np
import trimesh


def shape_factor(sides: int, softness: float, theta: np.ndarray) -> np.ndarray:
    """Distance from the centre to the outline at angle `theta`, for an outline whose corners are at distance 1.

    `sides` = 0 is a circle. A regular polygon has a flat face centred on +X (so a square sits square to the axes); its corners are at
    distance 1. `softness` (0 to 1) blends the polygon towards the circle through its corners: 0 is the sharp polygon, 1 is the circle.
    """
    theta = np.asarray(theta, dtype=float)
    if sides == 0:
        return np.ones_like(theta)
    sector = 2 * np.pi / sides
    local = np.mod(theta + sector / 2, sector) - sector / 2  # angle from the middle of the nearest flat face
    polygon = np.cos(np.pi / sides) / np.cos(local)
    return polygon + softness * (1.0 - polygon)


def flat_factor(sides: int, softness: float) -> float:
    """The smallest value of `shape_factor`: the distance to the middle of a flat face (1 for a circle)."""
    if sides == 0:
        return 1.0
    flat = float(np.cos(np.pi / sides))
    return flat + softness * (1.0 - flat)


def outline_extent(sides: int, softness: float, samples: int = 1440) -> tuple[float, float]:
    """(width along X, width along Y) of the outline for corners at distance 1."""
    theta = np.linspace(0, 2 * np.pi, samples, endpoint=False)
    g = shape_factor(sides, softness, theta)
    x, y = g * np.cos(theta), g * np.sin(theta)
    return float(x.max() - x.min()), float(y.max() - y.min())


def points_around(requested: int, sides: int) -> int:
    """How many points to put around the axis: at least `requested`, a multiple of 2 x sides so every corner (and every flat's middle) is a point."""
    step = 2 * sides if sides else 2
    return max(step, -(-requested // step) * step)


def revolve(profile: list[tuple[float, float]], around: int, sides: int = 0, softness: float = 0.0) -> trimesh.Trimesh:
    """The solid made by turning the closed `profile` (r, z) around the Z axis. The result is one closed shell with outward normals."""
    theta = 2 * np.pi * np.arange(around) / around
    g = shape_factor(sides, softness, theta)

    blocks: list[np.ndarray] = []
    first: list[int] = []  # index of the first vertex of every profile point
    on_axis: list[bool] = []
    count = 0
    for r, z in profile:
        first.append(count)
        if r == 0:
            on_axis.append(True)
            block = np.array([[0.0, 0.0, z]])
        else:
            on_axis.append(False)
            block = np.column_stack([r * g * np.cos(theta), r * g * np.sin(theta), np.full(around, z)])
        blocks.append(block)
        count += len(block)
    points = np.vstack(blocks)

    faces: list[tuple[int, int, int]] = []
    n = len(profile)
    for i in range(n):
        j = (i + 1) % n
        if on_axis[i] and on_axis[j]:
            continue  # a stretch of the axis: no surface
        for k in range(around):
            k1 = (k + 1) % around
            if on_axis[i]:
                faces.append((first[i], first[j] + k1, first[j] + k))
            elif on_axis[j]:
                faces.append((first[i] + k, first[i] + k1, first[j]))
            else:
                a0, a1, b0, b1 = first[i] + k, first[i] + k1, first[j] + k, first[j] + k1
                faces.append((a0, a1, b1))
                faces.append((a0, b1, b0))

    mesh = trimesh.Trimesh(vertices=points, faces=np.array(faces), process=False)
    if mesh.volume < 0:  # a profile listed the wrong way round: turn the faces so the normals point out
        mesh.invert()
    return mesh
