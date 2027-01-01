"""Picture Frame v0.1: a flat frame whose photo slides into a pocket through one open edge (docs/decisions/0019).

One closed mesh, lying flat on the bed, the back down (its long side along X). From the bed up, all with the same rounded outline:

    back plate    z = 0 .. back                     solid
    pocket layer  z = back .. back + pocket         a ring of wall around the pocket; the pocket is the photo grown by `clearance` on each
                                                    side, and it is open on one edge (a channel from the pocket through the wall)
    front layer   z = back + pocket .. thickness    the border, with a window of the photo shrunk by `lip` on each side; the front of the
                                                    border can be shaped (chamfer, round, cove) over its outer `profile_mm`

    outer size = photo + 2 x (border - lip)      (the border is measured from the edge of the window to the outer edge)

The shaped front is built as thin stacked slabs (0.2 mm, the layer height the frame is printed at), each with its outline moved in by the
amount the profile needs at that height, and the slabs are united with the rest by manifold (as for the cookie cutters).
"""
from __future__ import annotations

from typing import Literal

import numpy as np
import trimesh
from pydantic import BaseModel, Field, model_validator
from shapely.geometry import Polygon, box

from parametric_generator.build_volume import DEFAULT_VOLUME, describe, safe_size
from parametric_generator.contract import Generator

MIN_WALL_MM = 3.0           # the wall around the pocket, beside the photo
MIN_FRONT_EDGE_MM = 1.2     # what is left of the front layer at the outer edge after the profile is cut
SLAB_MM = 0.2               # thickness of the slabs the shaped front is stacked from (the printing layer height)
MIN_GAP_TO_WINDOW_MM = 1.0  # the profile stops this far before the window


class FrameParams(BaseModel):
    photo_long_mm: float = Field(130.0, ge=40, le=160, description="Long side of the photo (along X). 130 = a 9 x 13 cm print")
    photo_short_mm: float = Field(90.0, ge=30, le=130, description="Short side of the photo (along Y)")
    border_mm: float = Field(18.0, ge=8, le=47, description="Visible width of the frame: from the edge of the window to the outer edge")
    lip_mm: float = Field(3.0, ge=2, le=5, description="How far the frame overlaps the photo (the window is the photo minus this on each side)")
    thickness_mm: float = Field(8.0, ge=5, le=12, description="Total thickness of the frame")
    back_mm: float = Field(2.0, ge=1.2, le=4, description="Thickness of the back plate under the photo")
    pocket_mm: float = Field(1.2, ge=0.6, le=4, description="Height of the pocket: photo paper is about 0.3 mm, card 1 to 2 mm")
    clearance_mm: float = Field(0.4, ge=0.2, le=1.0, description="Extra room around the photo inside the pocket")
    opening_side: Literal["right", "left", "front", "back"] = Field(
        "right", description="Which edge the photo slides in through. The short edges (right, left) bridge the shorter span"
    )
    profile: Literal["flat", "chamfer", "round", "cove"] = Field("flat", description="Shape of the front of the border (the lip stays flat)")
    profile_mm: float = Field(
        3.0, ge=1, le=12, description="Size of the chamfer, round or cove, measured in from the outer edge and down from the front",
        json_schema_extra={"show_when": {"profile": ["chamfer", "round", "cove"]}},
    )
    corner_radius_mm: float = Field(4.0, ge=0, le=30, description="Rounds the outer corners of the frame")

    @model_validator(mode="after")
    def _fits(self) -> "FrameParams":
        if self.photo_short_mm > self.photo_long_mm:
            raise ValueError("Give the long side of the photo first: the short side is longer than the long side.")
        wall = self.border_mm - self.lip_mm - self.clearance_mm
        if wall < MIN_WALL_MM:
            raise ValueError(
                f"The border is too narrow to hold the pocket: {wall:.1f} mm of wall is left beside the photo and it needs at least {MIN_WALL_MM:g} mm. "
                f"Make the border at least {self.lip_mm + self.clearance_mm + MIN_WALL_MM:g} mm or the lip and the clearance smaller."
            )
        front = self.thickness_mm - self.back_mm - self.pocket_mm
        if front < 1.6:
            raise ValueError(
                f"The pocket leaves only {front:.1f} mm for the front of the frame (thickness {self.thickness_mm:g} - back {self.back_mm:g} - pocket {self.pocket_mm:g}); "
                f"it needs at least 1.6 mm. Make the frame thicker or the back or the pocket thinner."
            )
        if self.profile != "flat":
            if self.profile_mm > front - MIN_FRONT_EDGE_MM:
                raise ValueError(
                    f"The {self.profile} is too deep: the front layer is {front:.1f} mm thick and at least {MIN_FRONT_EDGE_MM:g} mm must stay at the outer edge. "
                    f"Use a profile of at most {max(front - MIN_FRONT_EDGE_MM, 0):.1f} mm or a thicker frame."
                )
            if self.profile_mm > self.border_mm - self.lip_mm - MIN_GAP_TO_WINDOW_MM:
                raise ValueError(
                    f"The {self.profile} would reach the window: it is {self.profile_mm:g} mm wide and the border has {self.border_mm - self.lip_mm:g} mm beyond the lip. "
                    f"Use a smaller profile or a wider border."
                )
        ox, oy = _outer_half(self)
        if self.corner_radius_mm > min(ox, oy) - 5:
            raise ValueError(f"The corner radius is too big for the frame: at most {min(ox, oy) - 5:.0f} mm.")
        box_mm = safe_size(DEFAULT_VOLUME)
        if 2 * ox > box_mm[0] or 2 * oy > box_mm[1]:
            raise ValueError(
                f"The frame would be {2 * ox:.0f} x {2 * oy:.0f} mm; the safe maximum of the {describe(DEFAULT_VOLUME)} print box is {box_mm[0]:g} x {box_mm[1]:g} mm. "
                f"Make the border narrower (at most {_widest_border(self, box_mm):.1f} mm for this photo) or use a smaller photo."
            )
        return self


def _outer_half(p: FrameParams) -> tuple[float, float]:
    grow = p.border_mm - p.lip_mm
    return p.photo_long_mm / 2 + grow, p.photo_short_mm / 2 + grow


def _widest_border(p: FrameParams, box_mm) -> float:
    """The widest border that keeps this photo inside the box."""
    room = min((box_mm[0] - p.photo_long_mm) / 2, (box_mm[1] - p.photo_short_mm) / 2)
    return room + p.lip_mm


def _rounded_rect(hx: float, hy: float, radius: float) -> Polygon:
    if radius <= 0:
        return box(-hx, -hy, hx, hy)
    return box(-hx + radius, -hy + radius, hx - radius, hy - radius).buffer(radius, resolution=32)


def _slab(polygon, z0: float, z1: float) -> trimesh.Trimesh | None:
    if polygon.is_empty or polygon.area < 1e-6 or z1 - z0 < 1e-9:
        return None
    polys = [polygon] if polygon.geom_type == "Polygon" else list(polygon.geoms)
    meshes = []
    for poly in polys:
        m = trimesh.creation.extrude_polygon(poly, z1 - z0, engine="earcut")
        m.apply_translation([0, 0, z0])
        meshes.append(m)
    return meshes[0] if len(meshes) == 1 else trimesh.util.concatenate(meshes)


def profile_height(kind: str, size: float, d: np.ndarray) -> np.ndarray:
    """How far below the flat front the shaped front is at distance `d` in from the outer edge (0 at d >= size), all in mm.

    chamfer: a straight slope; round: a quarter circle that meets the outer wall and the flat front tangentially; cove: the hollow quarter circle.
    """
    d = np.clip(np.asarray(d, dtype=float), 0.0, size)
    if kind == "chamfer":
        drop = size - d
    elif kind == "round":
        drop = size - np.sqrt(np.maximum(size**2 - (size - d) ** 2, 0.0))
    elif kind == "cove":
        drop = size - (size - np.sqrt(np.maximum(size**2 - d**2, 0.0)))
    else:
        return np.zeros_like(d)
    return drop


def _distance_for_height(kind: str, size: float, up: float) -> float:
    """The smallest distance in from the outer edge where the shaped front is at least `up` mm above its lowest point (0 <= up <= size)."""
    grid = np.linspace(0.0, size, 2001)
    rise = size - profile_height(kind, size, grid)  # 0 at the outer edge, size at d = size
    index = int(np.searchsorted(rise, up - 1e-9))
    return float(grid[min(index, len(grid) - 1)])


def frame_mesh(p: FrameParams) -> trimesh.Trimesh:
    ox, oy = _outer_half(p)
    outer = _rounded_rect(ox, oy, p.corner_radius_mm)
    window = box(-p.photo_long_mm / 2 + p.lip_mm, -p.photo_short_mm / 2 + p.lip_mm, p.photo_long_mm / 2 - p.lip_mm, p.photo_short_mm / 2 - p.lip_mm)
    px, py = p.photo_long_mm / 2 + p.clearance_mm, p.photo_short_mm / 2 + p.clearance_mm
    pocket = box(-px, -py, px, py)
    far = max(ox, oy) + 5
    channel = {
        "right": box(0, -py, far, py), "left": box(-far, -py, 0, py),
        "front": box(-px, -far, px, 0), "back": box(-px, 0, px, far),
    }[p.opening_side]
    z_pocket, z_front = p.back_mm, p.back_mm + p.pocket_mm
    top = p.thickness_mm

    parts = [_slab(outer, 0.0, z_pocket), _slab(outer.difference(pocket.union(channel)), z_pocket, z_front)]
    front_ring = outer.difference(window)
    if p.profile == "flat":
        parts.append(_slab(front_ring, z_front, top))
    else:
        size = p.profile_mm
        low = top - size  # the front is flat-topped at the outer edge's height `low` and rises to `top` at d = size
        parts.append(_slab(front_ring, z_front, low))
        steps = max(1, int(round(size / SLAB_MM)))
        for k in range(steps):
            z0, z1 = low + k * size / steps, low + (k + 1) * size / steps
            d = _distance_for_height(p.profile, size, (z0 + z1) / 2 - low)
            parts.append(_slab(outer.buffer(-d, join_style="round", resolution=32).difference(window), z0, z1))
    mesh = trimesh.boolean.union([m for m in parts if m is not None], engine="manifold")
    return mesh


class FrameGenerator(Generator):
    id = "frame"
    name = "Picture Frame"
    version = "0.1.0"
    Params = FrameParams
    # A flat frame is never printed in spiral (vase) mode; the supports advice stays: it explains the bridge over the pocket.
    skip_advice = ("vase_mode",)

    def build(self, params: FrameParams) -> trimesh.Trimesh:
        return frame_mesh(params)


GENERATOR = FrameGenerator()
