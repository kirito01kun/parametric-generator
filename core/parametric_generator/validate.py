"""Printability checks (docs/architecture.md, section 4).

`validate(mesh)` returns a list of `Issue`. An "error" blocks export, a "warning" is only shown.

Checks: watertight, consistent winding, positive volume, degenerate/duplicate faces, bottom on
Z = 0, flat bed contact, minimum wall thickness, overhangs, size limit (an error), triangle budget.

The wall-thickness and overhang checks are tunable per call (keyword arguments), so a generator
with special needs (for example vase-mode shapes that ignore overhangs) can be validated with
different limits by whoever calls `validate`, without changing the generator contract.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import trimesh

from .build_volume import DEFAULT_VOLUME, SAFETY_MARGIN_MM, print_box, safe_size  # noqa: F401

# Every generated model must fit inside its print box (X, Y, Z in mm), with a safety margin on every
# side (brim/skirt, bed edges, slicer placement). The box depends on the build volume variant
# (build_volume.py); these constants are the default variant, used by generators without a
# `build_volume` parameter. Generators keep their parameter limits under the safe size so it cannot
# be exceeded, and validate() enforces it as an error: pass the variant's safe size as `build_volume`.
PRINT_BOX_MM = print_box(DEFAULT_VOLUME)
SAFE_MAX_SIZE_MM = safe_size(DEFAULT_VOLUME)  # (175, 145, 95)
SAFE_MAX_XY_MM = min(SAFE_MAX_SIZE_MM[:2])  # for round shapes: the widest allowed diameter
SAFE_MAX_HEIGHT_MM = SAFE_MAX_SIZE_MM[2]
DEFAULT_BUILD_VOLUME_MM = SAFE_MAX_SIZE_MM
MAX_TRIANGLES = 1_500_000

DEFAULT_MIN_WALL_MM = 0.8          # 2 x a 0.4 mm nozzle
DEFAULT_OVERHANG_LIMIT_DEG = 45.0  # measured from vertical: 0 = vertical wall, 90 = flat ceiling
DEFAULT_OVERHANG_MIN_AREA_MM2 = 10.0
DEFAULT_MIN_BED_CONTACT_MM2 = 25.0
DEFAULT_WALL_SAMPLES = 600

_BED_TOL_MM = 0.01
_RAY_PAIR_BUDGET = 60_000_000  # rays x triangles tested per wall check, keeps big meshes fast


@dataclass
class Issue:
    severity: str  # "error" blocks export, "warning" is only shown
    code: str
    message: str


# --------------------------------------------------------------------------------------
# Measurements (public so tests, the API and generators can reuse them)
# --------------------------------------------------------------------------------------

def measure_wall_thickness(mesh: trimesh.Trimesh, samples: int = DEFAULT_WALL_SAMPLES) -> np.ndarray:
    """Local wall thickness in mm at sampled points of the surface.

    For each sample (a face chosen at random, weighted by area, with a fixed seed so results are
    repeatable) a ray is shot from the face centre into the material, against the face normal.
    The distance to the first surface it meets is the thickness there. Needs a watertight mesh
    with outward normals. Large meshes get fewer samples so the check stays fast.
    """
    faces = len(mesh.faces)
    if faces == 0:
        return np.empty(0)
    samples = int(max(50, min(samples, _RAY_PAIR_BUDGET // faces)))

    area = mesh.area_faces
    total = area.sum()
    if total <= 0:
        return np.empty(0)
    rng = np.random.default_rng(0)
    picked = rng.choice(faces, size=min(samples, faces), replace=False, p=area / total)

    tri = mesh.triangles
    v0 = tri[:, 0]
    e1 = tri[:, 1] - v0
    e2 = tri[:, 2] - v0
    normals = mesh.face_normals[picked]
    nudge = 1e-3  # start just inside the material so the starting face is never hit
    origins = tri[picked].mean(axis=1) - normals * nudge
    directions = -normals

    out = np.full(len(picked), np.inf)
    chunk = max(1, 1_500_000 // faces)
    for start in range(0, len(picked), chunk):
        d = directions[start:start + chunk][:, None, :]
        o = origins[start:start + chunk][:, None, :]
        h = np.cross(d, e2[None])
        det = np.einsum("mk,rmk->rm", e1, h)
        with np.errstate(divide="ignore", invalid="ignore"):
            inv = 1.0 / det
            s = o - v0[None]
            u = np.einsum("rmk,rmk->rm", s, h) * inv
            q = np.cross(s, e1[None])
            v = np.einsum("rk,rmk->rm", directions[start:start + chunk], q) * inv
            t = np.einsum("mk,rmk->rm", e2, q) * inv
            hit = (np.abs(det) > 1e-12) & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-6)
        t = np.where(hit, t, np.inf)
        out[start:start + chunk] = t.min(axis=1) + nudge
    return out[np.isfinite(out)]


def overhang_stats(mesh: trimesh.Trimesh, limit_deg: float = DEFAULT_OVERHANG_LIMIT_DEG) -> tuple[float, float]:
    """(area in mm2 of faces that overhang more than limit_deg, worst overhang angle in degrees).

    The angle is measured from vertical. Faces lying on the bed (Z = 0) are not overhangs.
    """
    if len(mesh.faces) == 0:
        return 0.0, 0.0
    down = np.clip(-mesh.face_normals[:, 2], 0.0, 1.0)  # 0 = vertical or facing up, 1 = flat ceiling
    angle = np.degrees(np.arcsin(down))
    on_bed = mesh.triangles[:, :, 2].max(axis=1) <= _BED_TOL_MM
    over = (angle > limit_deg) & ~on_bed
    if not over.any():
        return 0.0, 0.0
    return float(mesh.area_faces[over].sum()), float(angle[over].max())


def bed_contact_area(mesh: trimesh.Trimesh) -> float:
    """Area in mm2 of downward-facing surface lying on Z = 0."""
    on_bed = mesh.triangles[:, :, 2].max(axis=1) <= _BED_TOL_MM
    flat_down = mesh.face_normals[:, 2] < -0.99
    return float(mesh.area_faces[on_bed & flat_down].sum())


# --------------------------------------------------------------------------------------
# The gate
# --------------------------------------------------------------------------------------

def validate(
    mesh: trimesh.Trimesh,
    build_volume=DEFAULT_BUILD_VOLUME_MM,
    *,
    min_wall_mm: float = DEFAULT_MIN_WALL_MM,
    overhang_limit_deg: float | None = DEFAULT_OVERHANG_LIMIT_DEG,
    overhang_min_area_mm2: float = DEFAULT_OVERHANG_MIN_AREA_MM2,
    min_bed_contact_mm2: float = DEFAULT_MIN_BED_CONTACT_MM2,
    wall_samples: int = DEFAULT_WALL_SAMPLES,
    thickness: np.ndarray | None = None,
) -> list[Issue]:
    """Run every printability check.

    Pass `overhang_limit_deg=None` to skip the overhang check (for shapes that do not need
    supports by design) and `min_wall_mm=0` to skip the wall check. `thickness` is an optional
    result of `measure_wall_thickness(mesh)` the caller already has, so it is not measured twice.
    """
    issues: list[Issue] = []
    solid = True  # normals can be trusted, so the geometric checks below make sense

    if not mesh.is_watertight:
        issues.append(Issue("error", "not_watertight", "Mesh has holes or open edges."))
        solid = False
    if not mesh.is_winding_consistent:
        issues.append(Issue("error", "bad_winding", "Triangle orientation is inconsistent."))
        solid = False
    if mesh.is_watertight and mesh.volume <= 0:
        issues.append(Issue("error", "bad_volume", "Volume is zero or negative (inverted normals?)."))
        solid = False

    degenerate = int((mesh.area_faces < 1e-9).sum())
    if degenerate:
        issues.append(Issue("error", "degenerate_faces", f"{degenerate} triangles have zero area."))
    sorted_faces = np.sort(mesh.faces, axis=1)
    duplicates = len(sorted_faces) - len(np.unique(sorted_faces, axis=0))
    if duplicates:
        issues.append(Issue("error", "duplicate_faces", f"{duplicates} triangles are duplicated."))

    if abs(float(mesh.bounds[0][2])) > 0.01:
        issues.append(Issue("error", "not_on_bed", f"Bottom is at Z={mesh.bounds[0][2]:.2f} mm, expected 0."))
    elif solid and bed_contact_area(mesh) < min_bed_contact_mm2:
        issues.append(Issue(
            "warning", "small_bed_contact",
            f"Only {bed_contact_area(mesh):.1f} mm2 touches the bed (wants at least {min_bed_contact_mm2:g} mm2); "
            "the print may not stick.",
        ))

    if solid and not degenerate and not duplicates:
        if min_wall_mm > 0:
            if thickness is None:
                thickness = measure_wall_thickness(mesh, wall_samples)
            if thickness.size:
                # The 1st percentile, not the single smallest sample: a lone reading at a rim or an
                # edge is a measuring artifact, a real thin region covers more than 1% of the surface.
                thinnest = float(np.percentile(thickness, 1))
                if thinnest < min_wall_mm:
                    share = 100.0 * float((thickness < min_wall_mm).mean())
                    severity = "error" if thinnest < min_wall_mm / 2 else "warning"
                    issues.append(Issue(
                        severity, "thin_wall",
                        f"Walls get as thin as {thinnest:.2f} mm (limit {min_wall_mm:g} mm); "
                        f"{share:.0f}% of sampled points are below the limit.",
                    ))
        if overhang_limit_deg is not None:
            area, worst = overhang_stats(mesh, overhang_limit_deg)
            if area >= overhang_min_area_mm2:
                issues.append(Issue(
                    "warning", "overhang",
                    f"{area:.0f} mm2 overhangs more than {overhang_limit_deg:g} degrees "
                    f"(worst {worst:.0f}); supports or a different shape may be needed.",
                ))

    # One part, or several closed shells in one file (a pot and its lid, docs/decisions/0015): each must fit the box on its own,
    # because the slicer places them separately.
    parts = mesh.split(only_watertight=False) if mesh.body_count > 1 else [mesh]
    for number, part in enumerate(parts, start=1):
        size = part.bounds[1] - part.bounds[0]
        if any(s > limit for s, limit in zip(size, build_volume)):
            what = "Size" if len(parts) == 1 else f"Part {number} of {len(parts)} is"
            issues.append(Issue(
                "error", "too_big",
                f"{what} {size[0]:.1f}x{size[1]:.1f}x{size[2]:.1f} mm and exceeds the safe maximum of "
                f"{build_volume[0]:g}x{build_volume[1]:g}x{build_volume[2]:g} mm."
                if len(parts) > 1 else
                f"Size {size[0]:.1f}x{size[1]:.1f}x{size[2]:.1f} mm exceeds the safe maximum of "
                f"{build_volume[0]:g}x{build_volume[1]:g}x{build_volume[2]:g} mm.",
            ))
    if len(mesh.faces) > MAX_TRIANGLES:
        issues.append(Issue("warning", "too_many_triangles", f"{len(mesh.faces)} triangles is very heavy."))
    return issues


CHECK_OPTION_NAMES = frozenset({"min_wall_mm", "overhang_limit_deg", "overhang_min_area_mm2", "min_bed_contact_mm2"})


def has_errors(issues: list[Issue]) -> bool:
    return any(i.severity == "error" for i in issues)
