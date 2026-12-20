"""Print-fit advice: hints a slicer would not give until you slice. Advice only, never an error.

    items = advise(mesh, printer)     # list of dicts: code, title, message, data

Three kinds of hint (README M13, docs/decisions/0009-print-fit-advice.md):

* ``supports``     do the overhangs need support, and about how much plastic would it be
* ``orientation``  would printing it upside down, on its side or on a big flat face need much less support
* ``vase_mode``    for open containers: could the slicer print it as one continuous spiral wall

Supports: every face that leans out more than the overhang limit (45 degrees from vertical) gets a ray shot straight
down; the distance to whatever is below (the model or the bed) is the height of support under it, and
support volume = sum of (face area seen from above x that height). The weight assumes the support is 15 % dense.
Orientation: the six axis directions and the largest flat faces are tried (the model is turned, never changed), and a
turn is suggested only when it saves a clear amount of support, still fits a print box and rests on enough bed area.
Vase mode: the model is sliced at many heights; it qualifies when the outer outline is one closed loop at every
height and never leans outward by more than the overhang limit from one height to the next.

These are estimates from the mesh alone. A slicer's own supports differ (tree supports use less, and
its overhang angle is a setting).
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import trimesh

from .build_volume import BUILD_VOLUMES_MM, safe_size
from .estimate import WIDTH_FACTOR
from .printers import Printer, material_density
from .validate import (
    DEFAULT_MIN_BED_CONTACT_MM2,
    DEFAULT_OVERHANG_LIMIT_DEG,
    DEFAULT_OVERHANG_MIN_AREA_MM2,
    overhang_stats,
)

SUPPORT_FILL = 0.15  # share of the support volume that is plastic
MAX_SUPPORT_RAYS = 1200
SAVES_AT_LEAST_G = 1.0  # an orientation is only suggested if it saves this much support ...
SAVES_AT_LEAST_SHARE = 0.4  # ... and at least this share of it
VASE_LEVELS = 70
_NUDGE = 1e-3


# --------------------------------------------------------------------------------------
# Rays and supports
# --------------------------------------------------------------------------------------

def _distance_down(mesh: trimesh.Trimesh, origins: np.ndarray) -> np.ndarray:
    """How far straight down from each origin the first triangle is (inf: nothing below).

    Triangles are first narrowed by their outline seen from above (a cheap box test), then tested exactly,
    so thousands of rays against tens of thousands of triangles stay fast.
    """
    tri = mesh.triangles
    xy = tri[:, :, :2]
    lo, hi = xy.min(axis=1), xy.max(axis=1)
    out = np.full(len(origins), np.inf)
    chunk = max(1, 12_000_000 // max(1, len(tri)))
    for start in range(0, len(origins), chunk):
        o = origins[start:start + chunk]
        box = (o[:, None, 0] >= lo[None, :, 0]) & (o[:, None, 0] <= hi[None, :, 0]) \
            & (o[:, None, 1] >= lo[None, :, 1]) & (o[:, None, 1] <= hi[None, :, 1])
        ray, face = np.nonzero(box)
        if len(ray) == 0:
            continue
        a, b, c = tri[face, 0], tri[face, 1], tri[face, 2]
        e1, e2, w = (b - a)[:, :2], (c - a)[:, :2], o[ray, :2] - a[:, :2]
        den = e1[:, 0] * e2[:, 1] - e2[:, 0] * e1[:, 1]
        ok = np.abs(den) > 1e-12
        den = np.where(ok, den, 1.0)
        u = (w[:, 0] * e2[:, 1] - e2[:, 0] * w[:, 1]) / den
        v = (e1[:, 0] * w[:, 1] - w[:, 0] * e1[:, 1]) / den
        inside = ok & (u >= 0) & (v >= 0) & (u + v <= 1)
        z = a[:, 2] + u * (b - a)[:, 2] + v * (c - a)[:, 2]
        drop = o[ray, 2] - z
        valid = inside & (drop > 1e-6)
        best = np.full(len(o), np.inf)
        np.minimum.at(best, ray[valid], drop[valid])
        out[start:start + chunk] = best
    return out


def support_estimate(
    mesh: trimesh.Trimesh,
    limit_deg: float = DEFAULT_OVERHANG_LIMIT_DEG,
    max_rays: int = MAX_SUPPORT_RAYS,
) -> dict[str, float]:
    """{'overhang_area_mm2', 'volume_mm3'}: faces leaning out past the limit, and the space under them to the bed or the model."""
    zero = {"overhang_area_mm2": 0.0, "volume_mm3": 0.0}
    if len(mesh.faces) == 0:
        return zero
    nz = mesh.face_normals[:, 2]
    angle = np.degrees(np.arcsin(np.clip(-nz, 0.0, 1.0)))
    z_min = float(mesh.bounds[0][2])
    on_bed = mesh.triangles[:, :, 2].max(axis=1) <= z_min + 0.01
    over = np.where((angle > limit_deg) & ~on_bed)[0]
    if len(over) == 0:
        return zero
    area = mesh.area_faces[over]
    total = float(area.sum())
    picked = over
    if len(over) > max_rays:
        rng = np.random.default_rng(0)
        picked = rng.choice(over, size=max_rays, replace=False, p=area / total)
    centres = mesh.triangles_center[picked]
    origins = centres + mesh.face_normals[picked] * _NUDGE  # just outside the material
    hit = _distance_down(mesh, origins)
    drop = np.minimum(hit, centres[:, 2] - z_min)
    seen_from_above = np.abs(nz[picked])
    return {"overhang_area_mm2": total, "volume_mm3": float(total * (seen_from_above * drop).mean())}


def _support_item(mesh: trimesh.Trimesh, printer: Printer) -> tuple[dict, dict]:
    est = support_estimate(mesh)
    grams = est["volume_mm3"] / 1000.0 * SUPPORT_FILL * material_density(printer.material)
    data = {
        "needed": est["overhang_area_mm2"] >= DEFAULT_OVERHANG_MIN_AREA_MM2,
        "overhang_area_mm2": round(est["overhang_area_mm2"], 1),
        "support_volume_cm3": round(est["volume_mm3"] / 1000.0, 1),
        "support_weight_g": round(grams, 1),
    }
    if not data["needed"]:
        item = {
            "code": "supports",
            "title": "No supports needed",
            "message": f"Nothing leans out more than {DEFAULT_OVERHANG_LIMIT_DEG:g}° from vertical in this orientation.",
            "data": data,
        }
    else:
        item = {
            "code": "supports",
            "title": "Supports needed",
            "message": (
                f"{data['overhang_area_mm2']:.0f} mm² leans out more than {DEFAULT_OVERHANG_LIMIT_DEG:g}° from vertical. "
                f"Supports would add roughly {data['support_weight_g']:g} g of plastic "
                f"({data['support_volume_cm3']:g} cm³ of space to fill), plus time to print and clean up."
            ),
            "data": data,
        }
    return item, data


# --------------------------------------------------------------------------------------
# Orientation
# --------------------------------------------------------------------------------------

def _candidate_downs(mesh: trimesh.Trimesh) -> list[tuple[np.ndarray, str]]:
    """Directions to point at the bed (unit vector, how to say it). The first is the current one."""
    cands: list[tuple[np.ndarray, str]] = [
        (np.array([0.0, 0.0, -1.0]), "as it is"),
        (np.array([0.0, 0.0, 1.0]), "upside down"),
        (np.array([1.0, 0.0, 0.0]), "on its side"),
        (np.array([-1.0, 0.0, 0.0]), "on its side"),
        (np.array([0.0, 1.0, 0.0]), "on its side"),
        (np.array([0.0, -1.0, 0.0]), "on its side"),
    ]
    # the largest flat faces: group faces by direction (about 3 degrees) and rest the biggest groups on the bed
    key = np.round(mesh.face_normals / 0.05).astype(int)
    groups: dict[tuple, list] = {}
    for i, k in enumerate(map(tuple, key)):
        groups.setdefault(k, []).append(i)
    ranked = sorted(groups.values(), key=lambda idx: -mesh.area_faces[idx].sum())
    for idx in ranked[:4]:
        n = mesh.face_normals[idx].mean(axis=0)
        n = n / np.linalg.norm(n)
        if mesh.area_faces[idx].sum() < DEFAULT_MIN_BED_CONTACT_MM2:
            break
        if all(np.dot(-n, d) < math.cos(math.radians(5)) for d, _ in cands):
            cands.append((-n, "on its largest flat face"))
    return cands


def _turned(mesh: trimesh.Trimesh, down: np.ndarray) -> trimesh.Trimesh:
    turn = trimesh.geometry.align_vectors(down, [0.0, 0.0, -1.0])
    out = mesh.copy()
    out.apply_transform(turn)
    out.apply_translation([0.0, 0.0, -float(out.bounds[0][2])])
    return out


def _fits_a_print_box(mesh: trimesh.Trimesh) -> bool:
    size = mesh.bounds[1] - mesh.bounds[0]
    return any(all(s <= lim for s, lim in zip(size, safe_size(name))) for name in BUILD_VOLUMES_MM)


def _flat_contact_mm2(mesh: trimesh.Trimesh) -> float:
    on_bed = mesh.triangles[:, :, 2].max(axis=1) <= 0.01
    return float(mesh.area_faces[on_bed & (mesh.face_normals[:, 2] < -0.99)].sum())


def _orientation_item(mesh: trimesh.Trimesh, printer: Printer, current_g: float) -> dict | None:
    if current_g < SAVES_AT_LEAST_G:
        return None  # nothing worth saving
    density = material_density(printer.material)
    scored = []
    for down, how in _candidate_downs(mesh)[1:]:
        turned = _turned(mesh, down)
        if not _fits_a_print_box(turned) or _flat_contact_mm2(turned) < DEFAULT_MIN_BED_CONTACT_MM2:
            continue
        area, _ = overhang_stats(turned)
        scored.append((area, how, turned))
    scored.sort(key=lambda s: s[0])
    best = None
    for _, how, turned in scored[:3]:  # rays only for the few with the least overhang
        grams = support_estimate(turned)["volume_mm3"] / 1000.0 * SUPPORT_FILL * density
        if best is None or grams < best[0]:
            best = (grams, how, turned)
    if best is None:
        return None
    grams, how, turned = best
    saved = current_g - grams
    if saved < SAVES_AT_LEAST_G or saved < SAVES_AT_LEAST_SHARE * current_g:
        return None
    size = turned.bounds[1] - turned.bounds[0]
    return {
        "code": "orientation",
        "title": f"Print it {how}",
        "message": (
            f"Printed {how} it needs about {grams:.1f} g of support instead of {current_g:.1f} g. "
            f"It would stand {size[2]:.0f} mm tall and rest on about {_flat_contact_mm2(turned):.0f} mm² of bed. "
            "Turn it in your slicer; the model is unchanged."
        ),
        "data": {"how": how, "support_weight_g": round(grams, 1), "current_support_weight_g": round(current_g, 1),
                 "height_mm": round(float(size[2]), 1)},
    }


# --------------------------------------------------------------------------------------
# Vase (spiral) mode
# --------------------------------------------------------------------------------------

def _loops(segments: np.ndarray) -> list[np.ndarray]:
    """Closed outlines (N x 2 point arrays) from the line segments of a slice (segments: M x 2 x 3)."""
    if len(segments) == 0:
        return []
    pts = np.round(segments[:, :, :2].reshape(-1, 2), 4)
    ids = np.unique(pts, axis=0, return_inverse=True)[1].reshape(-1, 2)
    unique = np.unique(pts, axis=0)
    ends: dict[int, list[int]] = {}
    for si, (a, b) in enumerate(ids):
        ends.setdefault(int(a), []).append(si)
        ends.setdefault(int(b), []).append(si)
    seen = np.zeros(len(ids), dtype=bool)
    loops = []
    for start in range(len(ids)):
        if seen[start]:
            continue
        order = []
        seg, point = start, int(ids[start][0])
        while not seen[seg]:
            seen[seg] = True
            a, b = ids[seg]
            nxt = int(b) if int(a) == point else int(a)
            order.append(point)
            point = nxt
            options = [s for s in ends[point] if not seen[s]]
            if not options:
                break
            seg = options[0]
        if len(order) >= 3:
            loops.append(unique[order])
    return loops


def _inside(points: np.ndarray, loop: np.ndarray) -> np.ndarray:
    """Even-odd test: which of `points` lie inside the closed outline `loop`."""
    x, y = points[:, 0][:, None], points[:, 1][:, None]
    x0, y0 = loop[:, 0][None], loop[:, 1][None]
    x1, y1 = np.roll(loop[:, 0], -1)[None], np.roll(loop[:, 1], -1)[None]
    crosses = (y0 > y) != (y1 > y)
    with np.errstate(divide="ignore", invalid="ignore"):
        x_at = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
    return (crosses & (x < x_at)).sum(axis=1) % 2 == 1


def _distance_to_outline(points: np.ndarray, loop: np.ndarray) -> np.ndarray:
    a = loop[None]
    b = np.roll(loop, -1, axis=0)[None]
    ab = b - a
    ap = points[:, None, :] - a
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.clip((ap * ab).sum(-1) / np.where((ab**2).sum(-1) == 0, 1, (ab**2).sum(-1)), 0, 1)
    nearest = a + t[..., None] * ab
    return np.linalg.norm(points[:, None, :] - nearest, axis=-1).min(axis=1)


def _outer(loops: list[np.ndarray]) -> list[np.ndarray]:
    """The loops that are not inside another loop (the others are holes or islands inside holes)."""
    outer = []
    for i, loop in enumerate(loops):
        inside = sum(bool(_inside(loop[:1], other)[0]) for j, other in enumerate(loops) if j != i)
        if inside % 2 == 0:
            outer.append(loop)
    return outer


def vase_mode_check(mesh: trimesh.Trimesh, limit_deg: float = DEFAULT_OVERHANG_LIMIT_DEG) -> dict[str, Any] | None:
    """Slice the model and judge spiral printing. None when it is not an open container (nothing to say).

    Returns {'ok': bool, 'reason': str | None, 'split_at_mm': ..., 'worst_deg': ..., 'worst_at_mm': ...}.
    """
    z0, z1 = float(mesh.bounds[0][2]), float(mesh.bounds[1][2])
    height = z1 - z0
    if height < 5:
        return None
    levels = np.linspace(z0 + 0.3, z1 - 0.3, VASE_LEVELS)
    slices = []
    for z in levels:
        slices.append(_loops(trimesh.intersections.mesh_plane(mesh, [0, 0, 1], [0, 0, z])))
    top_loops = slices[-1]
    if len(top_loops) < 2 or len(_outer(top_loops)) != 1:
        return None  # no opening at the top: not a container
    dz = float(levels[1] - levels[0])
    previous = None
    worst, worst_z = 0.0, z0
    for z, loops in zip(levels, slices):
        outer = _outer(loops)
        if len(outer) != 1:
            return {"ok": False, "reason": "split", "split_at_mm": round(float(z - z0), 1) , "worst_deg": round(worst, 1), "worst_at_mm": round(worst_z - z0, 1)}
        if previous is not None:
            sample = outer[0][:: max(1, len(outer[0]) // 300)]
            outside = ~_inside(sample, previous)
            if outside.any():
                d = float(_distance_to_outline(sample[outside], previous).max())
                deg = math.degrees(math.atan2(d, dz))
                if deg > worst:
                    worst, worst_z = deg, float(z)
        previous = outer[0]
    ok = worst <= limit_deg
    return {"ok": ok, "reason": None if ok else "leans", "split_at_mm": None,
            "worst_deg": round(worst, 1), "worst_at_mm": round(worst_z - z0, 1)}


def _vase_item(mesh: trimesh.Trimesh, printer: Printer) -> dict | None:
    res = vase_mode_check(mesh)
    if res is None:
        return None
    wall = WIDTH_FACTOR * printer.nozzle_mm
    if res["ok"]:
        return {
            "code": "vase_mode",
            "title": "Can print in vase (spiral) mode",
            "message": (
                "The outside is one continuous wall and never leans out past "
                f"{DEFAULT_OVERHANG_LIMIT_DEG:g}°. In vase mode the slicer prints only that outer wall, one line "
                f"(about {wall:.2f} mm) thick, in one non-stop spiral: fast and smooth, but light and not watertight. "
                "Use your slicer's spiral vase option with a few solid bottom layers, 0% infill and no top layers, and check its preview."
            ),
            "data": {**res, "wall_mm": round(wall, 2)},
        }
    if res["reason"] == "split":
        why = f"at {res['split_at_mm']:g} mm height the outline has more than one separate part (a post inside, or two pieces)"
    else:
        why = f"the outside leans out up to {res['worst_deg']:g}° at {res['worst_at_mm']:g} mm height (the limit is {DEFAULT_OVERHANG_LIMIT_DEG:g}°)"
    return {
        "code": "vase_mode",
        "title": "Not suited to vase (spiral) mode",
        "message": f"A spiral needs one continuous outer wall that never leans out too far, but {why}. Print it with normal walls.",
        "data": {**res, "wall_mm": round(wall, 2)},
    }


# --------------------------------------------------------------------------------------
# Public
# --------------------------------------------------------------------------------------

def advise(mesh: trimesh.Trimesh, printer: Printer) -> list[dict[str, Any]]:
    """The hints for a solid mesh sitting on the bed (an empty list for anything else)."""
    if not (mesh.is_watertight and mesh.is_winding_consistent and mesh.volume > 0):
        return []
    items: list[dict[str, Any]] = []
    supports, data = _support_item(mesh, printer)
    items.append(supports)
    if data["needed"]:
        turn = _orientation_item(mesh, printer, data["support_weight_g"])
        if turn:
            items.append(turn)
    vase = _vase_item(mesh, printer)
    if vase:
        items.append(vase)
    return items
