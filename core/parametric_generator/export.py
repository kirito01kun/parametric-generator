from __future__ import annotations

from pathlib import Path

import trimesh


def export_stl(mesh: trimesh.Trimesh, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    mesh.export(path, file_type="stl")
    return path


def stl_bytes(mesh: trimesh.Trimesh) -> bytes:
    """Binary STL file content, for downloads."""
    return bytes(mesh.export(file_type="stl"))
