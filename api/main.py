"""HTTP API for the web UI. Run from the project root:

    python -m uvicorn api.main:app --reload --port 8000
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "core"), str(ROOT)]

from fastapi import Body, FastAPI, HTTPException, Response  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from api.preview import encode_mesh, preview_params  # noqa: E402
from parametric_generator import registry  # noqa: E402
from parametric_generator.build_volume import (  # noqa: E402
    BUILD_VOLUMES_MM,
    cap_schema,
    default_volume_of,
    print_box,
    volume_name_of,
)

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
def generator_schema(generator_id: str, build_volume: str | None = None):
    """JSON Schema of the generator's parameters (the UI builds its form from this).

    Size parameters (marked `limit_axis` by the generator) have their maximum lowered to the print
    box variant: `?build_volume=wide`, or the generator's own default variant when it is left out.
    """
    params_cls = _generator(generator_id).Params
    volume = build_volume or default_volume_of(params_cls)
    if volume not in BUILD_VOLUMES_MM:
        raise HTTPException(status_code=422, detail=f"Unknown build volume '{volume}'. Available: {', '.join(BUILD_VOLUMES_MM)}")
    return cap_schema(params_cls.model_json_schema(), volume)


@app.get("/api/generators/{generator_id}/presets")
def generator_presets(generator_id: str):
    gen = _generator(generator_id)
    path = registry.GENERATORS_DIR / gen.id / "presets.json"
    return json.loads(path.read_text()) if path.is_file() else {}


def _explain(err: ValidationError) -> str:
    """One readable sentence per problem, e.g. 'height_mm: Input should be ≤ 90'."""
    parts = []
    for e in err.errors():
        msg = e["msg"].removeprefix("Value error, ")
        parts.append(f"{e['loc'][0]}: {msg}" if e["loc"] else msg)
    return "; ".join(parts)


@app.post("/api/generators/{generator_id}/preview")
def generator_preview(generator_id: str, values: dict[str, Any] | None = Body(None)):
    """Parameters in, lightweight mesh out (binary format in api/preview.py).

    Missing parameters use their defaults. Resolution is capped for speed; the geometry is
    otherwise the same as an export. The `X-Print-Box-Mm` header gives the print box (X,Y,Z) in use. Invalid or impossible settings answer 422 with a message.
    """
    gen = _generator(generator_id)
    try:
        params = preview_params(gen.Params, values or {})
        mesh = gen.build(params)
    except ValidationError as err:
        raise HTTPException(status_code=422, detail=_explain(err))
    except ValueError as err:
        raise HTTPException(status_code=422, detail=str(err))
    box = print_box(volume_name_of(params))
    return Response(
        content=encode_mesh(mesh),
        media_type="application/octet-stream",
        headers={"X-Print-Box-Mm": ",".join(f"{side:g}" for side in box)},  # for the viewport's bed
    )
