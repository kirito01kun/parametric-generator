"""Preview helpers: a lighter build of a generator and a compact binary mesh for the UI.

Binary format (little endian), so the browser can read it without parsing text:
    uint32  vertex count (n)
    uint32  triangle count (m)
    float32 n * 3 vertex positions in mm (x, y, z; Z up)
    uint32  m * 3 vertex indices
"""
from __future__ import annotations

import struct
from typing import Any

import numpy as np
import trimesh

# Resolution fields a generator may have; the preview never goes above these values.
# Export uses the values as given, so only the resolution differs (README section 7).
PREVIEW_CAPS: dict[str, int] = {"segments": 96, "rings": 64}


def preview_params(params_cls: type, values: dict[str, Any]):
    """Validate `values` with the generator's Params model, then lower the resolution fields."""
    params = params_cls(**values)
    lowered = {
        name: min(getattr(params, name), cap)
        for name, cap in PREVIEW_CAPS.items()
        if name in params_cls.model_fields and getattr(params, name) > cap
    }
    return params.model_copy(update=lowered) if lowered else params


def encode_mesh(mesh: trimesh.Trimesh) -> bytes:
    """Pack a mesh into the binary preview format described above."""
    vertices = np.ascontiguousarray(mesh.vertices, dtype="<f4")
    faces = np.ascontiguousarray(mesh.faces, dtype="<u4")
    return struct.pack("<II", len(vertices), len(faces)) + vertices.tobytes() + faces.tobytes()
