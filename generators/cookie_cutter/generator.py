"""Cookie Cutter Library: one generator, a library of fixed outlines as its `shape` choice (see README.md and docs/decisions/0017).

The cookie is the inside of the cutter, `size_mm` long. The cutter is a wall around it with a flange at the foot and a thinned cutting edge at the top.
"""
from __future__ import annotations

import math
from typing import Literal

import trimesh
from pydantic import BaseModel, Field, model_validator

from parametric_generator.build_volume import DEFAULT_VOLUME, safe_size
from parametric_generator.contract import Generator
from parametric_generator.validate import DEFAULT_MIN_WALL_MM

from .geometry import cutter_mesh
from .library import LIBRARY, outline

SHAPE_IDS = tuple(LIBRARY.ids())
DEFAULT_SHAPE = "heart" if "heart" in SHAPE_IDS else SHAPE_IDS[0]


class CookieCutterParams(BaseModel):
    shape: Literal[SHAPE_IDS] = Field(  # type: ignore[valid-type]
        DEFAULT_SHAPE,
        description="Which outline from the library. The picture shows the cookie as you will see it on the dough.",
        json_schema_extra={"widget": "library"},
    )
    size_mm: float = Field(70.0, ge=25, le=160, description="Length of the longest side of the cookie (the inside of the cutter)")
    height_mm: float = Field(16.0, ge=8, le=40, description="Height of the cutter")
    wall_mm: float = Field(1.2, ge=0.8, le=3.0, description="Wall thickness (three printed lines at 1.2 mm)")
    edge_mm: float = Field(0.6, ge=0.4, le=3.0, description="Thickness of the cutting edge at the top")
    taper_mm: float = Field(2.0, ge=1.0, le=6.0, description="How far down the wall thins to the cutting edge")
    flange_mm: float = Field(4.0, ge=0.0, le=10.0, description="Width of the flange at the foot, to press on (0 = none)")
    flange_height_mm: float = Field(1.6, ge=1.0, le=4.0, description="Thickness of the flange")

    @model_validator(mode="after")
    def _fits(self) -> "CookieCutterParams":
        if self.edge_mm > self.wall_mm:
            raise ValueError(f"The cutting edge ({self.edge_mm:g} mm) cannot be thicker than the wall ({self.wall_mm:g} mm).")
        if self.height_mm < self.flange_height_mm + self.taper_mm + 2:
            raise ValueError(
                f"A {self.height_mm:g} mm cutter has no room for a {self.flange_height_mm:g} mm flange and a {self.taper_mm:g} mm taper: "
                f"make it at least {self.flange_height_mm + self.taper_mm + 2:g} mm tall or shorten the taper."
            )
        safe_x, safe_y, safe_z = safe_size(DEFAULT_VOLUME)
        if self.height_mm > safe_z:
            raise ValueError(f"Too tall: {self.height_mm:g} mm; the safe maximum is {safe_z:g} mm.")
        margin = 2 * (self.wall_mm + self.flange_mm)
        box = outline(self.shape, self.size_mm).bounds
        width, depth = box[2] - box[0] + margin, box[3] - box[1] + margin
        if width > safe_x or depth > safe_y:
            ratio = (box[3] - box[1]) / (box[2] - box[0])
            largest = min(safe_x - margin, (safe_y - margin) / ratio)
            raise ValueError(
                f"Too big: this cutter would be {width:.0f} x {depth:.0f} mm and the print box allows {safe_x:g} x {safe_y:g} mm. "
                f"The largest size for this shape is about {math.floor(max(largest, 0))} mm."
            )
        return self


class CookieCutterGenerator(Generator):
    id = "cookie_cutter"
    name = "Cookie Cutter"
    version = "0.1.0"
    Params = CookieCutterParams
    library = LIBRARY
    skip_advice = ("vase_mode",)  # a one-line spiral would ignore the wall and the flange

    def build(self, params: CookieCutterParams) -> trimesh.Trimesh:
        return cutter_mesh(
            outline(params.shape, params.size_mm),
            wall=params.wall_mm,
            edge=params.edge_mm,
            height=params.height_mm,
            taper=params.taper_mm,
            flange=params.flange_mm,
            flange_height=params.flange_height_mm,
        )

    def check_options(self, params: CookieCutterParams) -> dict:
        """The cutting edge is thin on purpose: allow walls down to 80 % of it instead of the general 0.8 mm limit."""
        limit = round(params.edge_mm * 0.8, 2)
        return {"min_wall_mm": limit} if limit < DEFAULT_MIN_WALL_MM else {}


GENERATOR = CookieCutterGenerator()
