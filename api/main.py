"""HTTP API for the web UI. Run from the project root:

    python -m uvicorn api.main:app --reload --port 8000
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "core"), str(ROOT)]

from fastapi import Body, FastAPI, HTTPException, Response  # noqa: E402
from fastapi.responses import FileResponse  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from api.preview import COLLAGE_CAPS, PREVIEW_CAPS, encode_mesh, preview_params  # noqa: E402
from parametric_generator import registry  # noqa: E402
from parametric_generator.build_volume import (  # noqa: E402
    BUILD_VOLUMES_MM,
    cap_schema,
    default_volume_of,
    describe,
    print_box,
    volume_name_of,
)
from parametric_generator import designs as design_store  # noqa: E402
from parametric_generator.printers import active_printer, all_printers, describe_printer  # noqa: E402
from parametric_generator.collage import render_collage, summarize_params  # noqa: E402
from parametric_generator.export import stl_bytes  # noqa: E402
from parametric_generator.gallery import gallery_dir, load_presets  # noqa: E402
from parametric_generator.report import check  # noqa: E402

# The live checks panel measures fewer wall points than the export gate, to answer quickly.
QUICK_WALL_SAMPLES = 300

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


@app.get("/api/printer")
def printer():
    """The active printer profile (config/printers.json): nozzle, layer height, material, safety margin and the
    print boxes with their safe sizes."""
    return describe_printer(active_printer())


@app.get("/api/printers")
def printers():
    """Every profile in the file, and which one is active."""
    active = active_printer().id
    return {"active": active, "printers": [describe_printer(p) for p in all_printers().values()]}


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


@app.get("/api/generators/{generator_id}/library")
def generator_library(generator_id: str):
    """The generator's library of fixed designs (for the shape browser), or 404 if it has none."""
    gen = _generator(generator_id)
    if gen.library is None:
        raise HTTPException(status_code=404, detail=f"'{generator_id}' has no library.")
    entries = gen.library.entries()
    return {"entries": entries, "categories": sorted({e["category"] for e in entries})}


@app.get("/api/generators/{generator_id}/library/{entry_id}/image")
def generator_library_image(generator_id: str, entry_id: str):
    """The picture of one library entry (an SVG)."""
    gen = _generator(generator_id)
    if gen.library is None:
        raise HTTPException(status_code=404, detail=f"'{generator_id}' has no library.")
    try:
        path = gen.library.image_path(entry_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"No library entry '{entry_id}'.")
    return Response(content=path.read_bytes(), media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=3600"})


@app.get("/api/generators/{generator_id}/presets")
def generator_presets(generator_id: str):
    gen = _generator(generator_id)
    path = registry.GENERATORS_DIR / gen.id / "presets.json"
    return json.loads(path.read_text()) if path.is_file() else {}


@app.get("/api/generators/{generator_id}/presets/{name}/image")
def preset_image(generator_id: str, name: str):
    """The gallery picture of a preset (a small PNG), 404 when the preset or its picture does not exist."""
    gen = _generator(generator_id)
    if name not in load_presets(gen.id):  # only names from presets.json: nothing else can be asked for
        raise HTTPException(status_code=404, detail=f"Unknown preset '{name}'.")
    path = gallery_dir(gen.id) / f"{name}.png"
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"No picture for '{name}' yet. Run: python cli/main.py gallery {gen.id}")
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "no-cache"})


def _design_call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except design_store.DesignNotFound as err:
        raise HTTPException(status_code=404, detail=str(err.args[0]))
    except design_store.DesignError as err:
        raise HTTPException(status_code=422, detail=str(err))


@app.get("/api/generators/{generator_id}/designs")
def list_saved_designs(generator_id: str):
    """The person's saved designs for this generator (designs/<id>/*.json), by name."""
    return _design_call(design_store.list_designs, _generator(generator_id))


@app.post("/api/generators/{generator_id}/designs", status_code=201)
def save_design(generator_id: str, body: dict[str, Any] = Body(...)):
    """Save the settings under a new name: `{"name": "...", "values": {...}}`. Settings the generator refuses answer 422."""
    return _design_call(design_store.create_design, _generator(generator_id), body.get("name"), body.get("values"))


@app.put("/api/generators/{generator_id}/designs/{design_id}")
def change_design(generator_id: str, design_id: str, body: dict[str, Any] = Body(...)):
    """Rename (`name`) and/or replace the settings (`values`) of a saved design."""
    return _design_call(
        design_store.update_design, _generator(generator_id), design_id, name=body.get("name"), values=body.get("values")
    )


@app.delete("/api/generators/{generator_id}/designs/{design_id}", status_code=204)
def remove_design(generator_id: str, design_id: str):
    _design_call(design_store.delete_design, _generator(generator_id), design_id)
    return Response(status_code=204)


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


# --------------------------------------------------------------------------------------
# M7: checks, STL export and the views image
# --------------------------------------------------------------------------------------

def _build(gen, values: dict[str, Any] | None, caps: dict[str, int] | None):
    """(params, mesh) for `values`. `caps=None` builds at the full resolution asked for (export)."""
    try:
        if caps is None:
            params = gen.Params(**(values or {}))
        else:
            params = preview_params(gen.Params, values or {}, caps)
        return params, gen.build(params)
    except ValidationError as err:
        raise HTTPException(status_code=422, detail=_explain(err))
    except ValueError as err:
        raise HTTPException(status_code=422, detail=str(err))


def _filename(generator_id: str, values: dict[str, Any] | None, suffix: str) -> str:
    """'vase-3fa91c20.stl': the same settings always give the same name."""
    digest = hashlib.sha1(json.dumps(values or {}, sort_keys=True).encode()).hexdigest()[:8]
    return f"{generator_id}-{digest}{suffix}"


def _download(content: bytes, media_type: str, filename: str, extra: dict[str, str] | None = None) -> Response:
    headers = {"Content-Disposition": f'attachment; filename="{filename}"', **(extra or {})}
    return Response(content=content, media_type=media_type, headers=headers)


@app.post("/api/generators/{generator_id}/check")
def generator_check(generator_id: str, values: dict[str, Any] | None = Body(None)):
    """Printability report for the settings (the live Checks panel).

    This is the quick version: it measures the preview-resolution mesh. `export/stl` repeats the
    full check at export resolution and is the one that decides.
    """
    gen = _generator(generator_id)
    params, mesh = _build(gen, values, PREVIEW_CAPS)
    return check(mesh, params, wall_samples=QUICK_WALL_SAMPLES, options=gen.check_options(params), skip_advice=gen.skip_advice, generator_id=gen.id).to_dict()


@app.post("/api/generators/{generator_id}/export/stl")
def generator_export_stl(generator_id: str, values: dict[str, Any] | None = Body(None)):
    """The STL file. Built at full resolution and refused (422) when a check finds an error."""
    gen = _generator(generator_id)
    params, mesh = _build(gen, values, None)
    report = check(mesh, params, options=gen.check_options(params), skip_advice=gen.skip_advice, generator_id=gen.id)
    if not report.ok:
        problems = " ".join(i.message for i in report.errors)
        raise HTTPException(status_code=422, detail=f"Export blocked: {problems}")
    return _download(
        stl_bytes(mesh), "model/stl", _filename(gen.id, values, ".stl"),
        {"X-Check-Warnings": str(len(report.warnings))},
    )


@app.post("/api/generators/{generator_id}/export/collage")
def generator_export_collage(generator_id: str, values: dict[str, Any] | None = Body(None)):
    """One PNG with the model from every direction and its measurements."""
    gen = _generator(generator_id)
    params, mesh = _build(gen, values, COLLAGE_CAPS)
    report = check(mesh, params, wall_samples=QUICK_WALL_SAMPLES, options=gen.check_options(params), skip_advice=gen.skip_advice, generator_id=gen.id)
    png = render_collage(
        mesh,
        title=f"{gen.name}  v{gen.version}",
        subtitle=summarize_params(params.model_dump()),
        report=report,
        facts=[("Print box", describe(volume_name_of(params)).replace("\u00d7", "x"))],
    )
    return _download(png, "image/png", _filename(gen.id, values, "-views.png"))
