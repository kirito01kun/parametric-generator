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

    def build(self, params: BaseModel) -> trimesh.Trimesh:
        raise NotImplementedError

    def build_default(self) -> trimesh.Trimesh:
        return self.build(self.Params())
