"""Minimal printability checks (v0). More checks (wall thickness, overhangs) come later."""
from __future__ import annotations

from dataclasses import dataclass

import trimesh

DEFAULT_BUILD_VOLUME_MM = (220.0, 220.0, 250.0)
MAX_TRIANGLES = 1_500_000


@dataclass
class Issue:
    severity: str  # "error" blocks export, "warning" is only shown
    code: str
    message: str


def validate(mesh: trimesh.Trimesh, build_volume=DEFAULT_BUILD_VOLUME_MM) -> list[Issue]:
    issues: list[Issue] = []
    if not mesh.is_watertight:
        issues.append(Issue("error", "not_watertight", "Mesh has holes or open edges."))
    if not mesh.is_winding_consistent:
        issues.append(Issue("error", "bad_winding", "Triangle orientation is inconsistent."))
    if mesh.is_watertight and mesh.volume <= 0:
        issues.append(Issue("error", "bad_volume", "Volume is zero or negative (inverted normals?)."))
    if abs(float(mesh.bounds[0][2])) > 0.01:
        issues.append(Issue("error", "not_on_bed", f"Bottom is at Z={mesh.bounds[0][2]:.2f} mm, expected 0."))
    size = mesh.bounds[1] - mesh.bounds[0]
    if any(s > limit for s, limit in zip(size, build_volume)):
        issues.append(Issue("warning", "too_big", f"Size {size[0]:.0f}x{size[1]:.0f}x{size[2]:.0f} mm exceeds build volume."))
    if len(mesh.faces) > MAX_TRIANGLES:
        issues.append(Issue("warning", "too_many_triangles", f"{len(mesh.faces)} triangles is very heavy."))
    return issues


def has_errors(issues: list[Issue]) -> bool:
    return any(i.severity == "error" for i in issues)
