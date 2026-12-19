"""HTTP API for the web UI. Run from the project root:

    python -m uvicorn api.main:app --reload --port 8000
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "core"), str(ROOT)]

from fastapi import FastAPI, HTTPException  # noqa: E402

from parametric_generator import registry  # noqa: E402

app = FastAPI(title="Parametric Generator API", version="0.1.0")


def _generator(generator_id: str):
    try:
        return registry.get(generator_id)
    except KeyError as err:
        raise HTTPException(status_code=404, detail=str(err.args[0]))


@app.get("/api/generators")
def list_generators():
    """Every generator found in generators/ (id, name, version)."""
    return [
        {"id": g.id, "name": g.name, "version": g.version}
        for g in (registry.get(gid) for gid in registry.available())
    ]


@app.get("/api/generators/{generator_id}/schema")
def generator_schema(generator_id: str):
    """JSON Schema of the generator's parameters (the UI builds its form from this)."""
    return _generator(generator_id).Params.model_json_schema()


@app.get("/api/generators/{generator_id}/presets")
def generator_presets(generator_id: str):
    gen = _generator(generator_id)
    path = registry.GENERATORS_DIR / gen.id / "presets.json"
    return json.loads(path.read_text()) if path.is_file() else {}
