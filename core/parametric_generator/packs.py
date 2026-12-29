"""Packs: every shape of a generator's library at several sizes, as STL files with a listing sheet, pictures and a print guide.

    summary = build_pack(gen, shape_ids, sizes=[50, 70, 90], out_dir=Path("out/packs/animals"), images=True)

Writes into `out_dir`:  stl/<id>-<size>mm.stl, views/<id>.png (one picture per shape, at the middle size), listing.csv, README.txt,
LICENSE.txt (only if `docs/pack-license.txt` exists: write that text yourself, this tool does not make licence terms up).
File names come from the shape id and size, and the zip has fixed timestamps, so running it again on unchanged shapes changes nothing.
A shape or size that cannot be built or fails a check is left out and named in the summary.
"""
from __future__ import annotations

import csv
import zipfile
from pathlib import Path
from typing import Any, Callable

from .build_volume import describe, volume_name_of
from .collage import render_collage, summarize_params
from .contract import Generator
from .export import export_stl
from .printers import active_printer
from .report import check

LISTING_FIELDS = (
    "id", "name", "category", "tags", "size_mm", "file", "width_mm", "depth_mm", "height_mm",
    "print_time_min", "weight_g", "checks", "source", "license",
)
ZIP_TIME = (2026, 1, 1, 0, 0, 0)


def _guide(gen: Generator, sizes: list[float], license_included: bool) -> str:
    printer = active_printer()
    s = printer.print_settings
    return "\n".join([
        f"{gen.name} pack",
        "=" * (len(gen.name) + 5),
        "",
        f"Sizes in this pack (length of the longest side of the cookie): {', '.join(f'{v:g}' for v in sizes)} mm.",
        "Each file is one cutter. The picture of a shape shows the cookie as you will see it on the dough; the cutter is pressed in upside down.",
        "",
        "How to print",
        f"- Stand the cutter on its flange, cutting edge up (the files are already in that position). Do not scale in the slicer.",
        f"- Made and tested for: {printer.name}. Layer height {printer.layer_height_mm:g} mm, {s.perimeters} wall lines, material {printer.material}.",
        "- No supports and no infill are needed: the cutter is all wall.",
        "- The cutting edge is thin on purpose (0.6 mm). Print slowly enough for clean walls and let it cool before removing it.",
        "",
        "Food contact",
        "- Printed plastic is porous. Use these cutters for dough, play-dough, clay or fondant unless you print with food-safe filament and know how to clean it.",
        "- Wash by hand in warm soapy water, do not use a dishwasher or heat.",
        "",
        "Licence" if license_included else "Licence: none included. Add your terms before you sell this pack.",
        *(["See LICENSE.txt."] if license_included else []),
        "",
    ])


def build_pack(
    gen: Generator,
    shape_ids: list[str],
    sizes: list[float],
    out_dir: Path,
    *,
    images: bool = False,
    id_param: str = "shape",
    size_param: str = "size_mm",
    license_file: Path | None = None,
    progress: Callable[[str], None] = lambda message: None,
) -> dict[str, Any]:
    if gen.library is None:
        raise ValueError(f"'{gen.id}' has no library to make a pack from.")
    if not sizes:
        raise ValueError("Give at least one size.")
    entries = {e["id"]: e for e in gen.library.entries()}
    unknown = [s for s in shape_ids if s not in entries]
    if unknown:
        raise ValueError(f"Unknown shape(s): {', '.join(unknown)}")
    meta = _library_rows(gen)

    out_dir = Path(out_dir)
    (out_dir / "stl").mkdir(parents=True, exist_ok=True)
    if images:
        (out_dir / "views").mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    skipped: list[str] = []
    middle = sorted(sizes)[len(sizes) // 2]

    for sid in shape_ids:
        for size in sorted(sizes):
            label = f"{sid} at {size:g} mm"
            try:
                params = gen.Params(**{id_param: sid, size_param: size})
                mesh = gen.build(params)
            except ValueError as err:
                skipped.append(f"{label}: {str(err).splitlines()[0][:160]}")
                continue
            report = check(mesh, params, options=gen.check_options(params), skip_advice=gen.skip_advice, generator_id=gen.id)
            if not report.ok:
                skipped.append(f"{label}: failed a check: {report.errors[0].message[:140]}")
                continue
            name = f"{sid}-{size:g}mm.stl"
            export_stl(mesh, out_dir / "stl" / name)
            extent = mesh.bounds[1] - mesh.bounds[0]
            est = report.estimate or {}
            info = meta.get(sid, {})
            rows.append({
                "id": sid, "name": entries[sid]["name"], "category": entries[sid]["category"], "tags": ";".join(entries[sid]["tags"]),
                "size_mm": f"{size:g}", "file": f"stl/{name}", "width_mm": f"{extent[0]:.1f}", "depth_mm": f"{extent[1]:.1f}",
                "height_mm": f"{extent[2]:.1f}", "print_time_min": est.get("time_min", ""), "weight_g": est.get("weight_g", ""),
                "checks": report.summary(), "source": info.get("source", ""), "license": info.get("license", ""),
            })
            if images and size == middle:
                png = render_collage(
                    mesh, title=f"{entries[sid]['name']} {gen.name.lower()}", subtitle=summarize_params(params.model_dump()),
                    report=report, facts=[("Print box", describe(volume_name_of(params)).replace("\u00d7", "x"))],
                )
                (out_dir / "views" / f"{sid}.png").write_bytes(png)
            progress(f"  {label}: {report.summary()}")

    with (out_dir / "listing.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=LISTING_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    has_license = license_file is not None and license_file.is_file()
    if has_license:
        (out_dir / "LICENSE.txt").write_text(license_file.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    (out_dir / "README.txt").write_text(_guide(gen, sorted(sizes), has_license), encoding="utf-8", newline="\n")
    return {"out_dir": out_dir, "files": len(rows), "shapes": len({r["id"] for r in rows}), "skipped": skipped, "license_included": has_license}


def _library_rows(gen: Generator) -> dict[str, dict[str, str]]:
    """Provenance (source, licence) per entry, if the library keeps it."""
    getter = getattr(gen.library, "entry", None)
    rows: dict[str, dict[str, str]] = {}
    if getter is None:
        return rows
    for e in gen.library.entries():
        entry = getter(e["id"])
        rows[e["id"]] = {"source": getattr(entry, "source", ""), "license": getattr(entry, "license", "")}
    return rows


def zip_pack(out_dir: Path, zip_path: Path) -> Path:
    """Zip a pack folder with fixed timestamps so the same files always give the same zip."""
    out_dir, zip_path = Path(out_dir), Path(zip_path)
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in sorted(p for p in out_dir.rglob("*") if p.is_file()):
            info = zipfile.ZipInfo(f"{out_dir.name}/{path.relative_to(out_dir).as_posix()}", date_time=ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, path.read_bytes())
    return zip_path
