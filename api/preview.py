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
# Export uses the values as given, so only the resolution differs (docs/architecture.md, section 5).
PREVIEW_CAPS: dict[str, int] = {"segments": 96, "rings": 64}
# The views image is drawn from a somewhat finer mesh than the live preview.
COLLAGE_CAPS: dict[str, int] = {"segments": 128, "rings": 96}


def preview_params(params_cls: type, values: dict[str, Any], caps: dict[str, int] | None = None):
    """Validate `values` with the generator's Params model, then lower the resolution fields."""
    caps = PREVIEW_CAPS if caps is None else caps
    params = params_cls(**values)
    lowered = {
        name: min(getattr(params, name), cap)
        for name, cap in caps.items()
        if name in params_cls.model_fields and getattr(params, name) > cap
    }
    return params.model_copy(update=lowered) if lowered else params


def encode_mesh(mesh: trimesh.Trimesh) -> bytes:
    """Pack a mesh into the binary preview format described above."""
    vertices = np.ascontiguousarray(mesh.vertices, dtype="<f4")
    faces = np.ascontiguousarray(mesh.faces, dtype="<u4")
    return struct.pack("<II", len(vertices), len(faces)) + vertices.tobytes() + faces.tobytes()
