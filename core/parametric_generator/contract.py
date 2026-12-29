"""The generator contract. Every generator in generators/<id>/generator.py provides one."""
from __future__ import annotations

import trimesh
from pydantic import BaseModel


class Generator:
    """Base class for generators.

    Rules (see docs/architecture.md, section 3): millimetres, Z-up, bottom at Z = 0, one watertight mesh,
    deterministic output, no I/O.
    """

    id: str = ""
    name: str = ""
    version: str = "0.0.0"
    Params: type[BaseModel]
    # Optional library of fixed designs (see generators/cookie_cutter): an object with `entries()` (a list of dicts with at least
    # id, name, category, tags) and `image_path(id)` (an SVG file). The web app shows a browser for a parameter marked widget "library".
    library = None
    # Codes of print-fit advice (advice.py: "supports", "orientation", "vase_mode") that do not apply to this kind of object and are left out of
    # the report. A cookie cutter is not a vase: spiral mode would ignore its wall and its flange.
    skip_advice: tuple[str, ...] = ()

    def build(self, params: BaseModel) -> trimesh.Trimesh:
        raise NotImplementedError

    def check_options(self, params: BaseModel) -> dict:
        """Settings for the printability checks that differ from the defaults, for these parameters.

        Keys are keyword arguments of `validate()`: `min_wall_mm`, `overhang_limit_deg` (None skips the check),
        `overhang_min_area_mm2`, `min_bed_contact_mm2`. A generator says so here when its shape makes a default check
        misleading: a cookie cutter's cutting edge is thinner than the default wall limit on purpose. Every use of this
        is reported to the person (the checks panel names the changed limits), so keep it small and say why in the README.
        """
        return {}

    def build_default(self) -> trimesh.Trimesh:
        return self.build(self.Params())
