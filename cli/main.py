"""Tiny command line interface.

    python cli/main.py list
    python cli/main.py export vase --preset twisted-tulip -o out/tulip.stl
    python cli/main.py export vase --set height_mm=150 --set ribs=10 -o out/custom.stl
    python cli/main.py export vase --set build_volume=wide --set base_radius_mm=60 -o out/wide.stl
    python cli/main.py collage vase --preset twisted-tulip -o out/tulip-views.png
    python cli/main.py gallery vase            # pictures of every preset in gallery/vase/
    python cli/main.py gallery vase --check    # list pictures that are missing or out of date
    python cli/main.py pack cookie_cutter --category animals --sizes 50,70,90 --images   # STL files + listing sheet + pictures, zipped
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "core"), str(ROOT)]

from parametric_generator import registry  # noqa: E402
from parametric_generator.build_volume import describe, safe_size, volume_name_of  # noqa: E402
from parametric_generator.collage import render_collage, summarize_params  # noqa: E402
from parametric_generator.export import export_stl  # noqa: E402
from parametric_generator.gallery import gallery_dir, load_presets, render_gallery, stale_presets  # noqa: E402
from parametric_generator.packs import build_pack, zip_pack  # noqa: E402
from parametric_generator.printers import active_printer, all_printers  # noqa: E402
from parametric_generator.report import check  # noqa: E402
from parametric_generator.validate import has_errors, validate  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Parametric Generator CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="list generators")
    sub.add_parser("printers", help="show the printer profiles (config/printers.json) and the active one")
    ex = sub.add_parser("export", help="build a model and write an STL")
    co = sub.add_parser("collage", help="write a PNG of the model from every direction, with measurements")
    ga = sub.add_parser("gallery", help="draw a picture of every preset into gallery/<generator>/")
    ga.add_argument("generator")
    ga.add_argument("--check", action="store_true", help="only list missing or out-of-date pictures (exit 1 if any)")
    ga.add_argument("--all", action="store_true", help="redraw every picture, not only the missing or out-of-date ones")
    pk = sub.add_parser("pack", help="make a pack of library shapes at several sizes: STL files, listing sheet, pictures, print guide, zip")
    pk.add_argument("generator")
    pk.add_argument("--category", help="only the shapes of this category (default: all)")
    pk.add_argument("--shapes", help="only these shape ids, comma separated")
    pk.add_argument("--sizes", default="50,70,90", help="sizes in mm, comma separated (default 50,70,90)")
    pk.add_argument("--images", action="store_true", help="also draw a views picture per shape (slower)")
    pk.add_argument("-o", "--output", help="folder for the packs (default out/packs)")
    for cmd in (ex, co):
        cmd.add_argument("generator")
        cmd.add_argument("--preset", help="named preset from the generator's presets.json")
        cmd.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="override a parameter")
    ex.add_argument("-o", "--output", help="output STL path (default out/<generator>.stl)")
    co.add_argument("-o", "--output", help="output PNG path (default out/<generator>-views.png)")
    args = ap.parse_args()

    if args.cmd == "list":
        print("\n".join(registry.available()) or "No generators found.")
        return 0

    if args.cmd == "printers":
        active = active_printer().id
        for pid, p in all_printers().items():
            print(f"{'*' if pid == active else ' '} {pid}: {p.name} | nozzle {p.nozzle_mm:g} mm, layer {p.layer_height_mm:g} mm, {p.material}, "
                  f"margin {p.safety_margin_mm:g} mm per side")
            for name in p.build_volumes:
                x, y, z = p.build_volumes[name]
                sx, sy, sz = p.safe_size(name)
                print(f"      {name}{' (default)' if name == p.default_volume else ''}: print box {x:g} x {y:g} x {z:g} mm, "
                      f"models up to {sx:g} x {sy:g} x {sz:g} mm")
        return 0

    gen = registry.get(args.generator)
    if args.cmd == "pack":
        if gen.library is None:
            sys.exit(f"'{gen.id}' has no library of shapes to make a pack from.")
        entries = gen.library.entries()
        if args.category:
            entries = [e for e in entries if e["category"] == args.category]
        if args.shapes:
            wanted = {s.strip() for s in args.shapes.split(",") if s.strip()}
            entries = [e for e in entries if e["id"] in wanted]
        if not entries:
            sys.exit("No shapes match.")
        try:
            sizes = [float(s) for s in args.sizes.split(",") if s.strip()]
        except ValueError:
            sys.exit(f"Sizes must be numbers in mm, for example 50,70,90 (got '{args.sizes}').")
        name = f"{gen.id}-{args.category or 'all'}" if not args.shapes else f"{gen.id}-selection"
        base = Path(args.output) if args.output else ROOT / "out" / "packs"
        summary = build_pack(gen, [e["id"] for e in entries], sizes, base / name, images=args.images,
                             license_file=ROOT / "docs" / "pack-license.txt", progress=print)
        zip_path = zip_pack(base / name, base / f"{name}.zip")
        print(f"\n{summary['files']} files for {summary['shapes']} shapes -> {zip_path}")
        for line in summary["skipped"]:
            print(f"  left out: {line}")
        if not summary["license_included"]:
            print("  note: no docs/pack-license.txt, so the pack has no licence text; add your terms before selling it.")
        return 0
    if args.cmd == "gallery":
        presets, out_dir = load_presets(gen.id), gallery_dir(gen.id)
        stale = stale_presets(gen, presets, out_dir)
        if args.check:
            print("Gallery is up to date." if not stale else "Out of date: " + ", ".join(stale))
            return 1 if stale else 0
        todo = None if args.all else stale
        drawn = render_gallery(gen, presets, out_dir, only=todo)
        print(f"Drew {len(drawn)} of {len(presets)} pictures in {out_dir}" + (f": {', '.join(drawn)}" if drawn else " (all current)"))
        return 0
    values: dict = {}
    if args.preset:
        presets = json.loads((registry.GENERATORS_DIR / gen.id / "presets.json").read_text())
        if args.preset not in presets:
            sys.exit(f"Unknown preset '{args.preset}'. Available: {', '.join(presets)}")
        values.update(presets[args.preset])
    for item in args.set:
        key, _, raw = item.partition("=")
        values[key] = json.loads(raw) if raw.replace(".", "", 1).lstrip("-").isdigit() else raw
    try:
        params = gen.Params(**values)
        mesh = gen.build(params)
    except ValueError as err:
        sys.exit(f"Invalid parameters: {err}")

    if args.cmd == "collage":
        report = check(mesh, params, options=gen.check_options(params), skip_advice=gen.skip_advice, generator_id=gen.id)
        png = render_collage(
            mesh,
            title=f"{gen.name}  v{gen.version}",
            subtitle=summarize_params(params.model_dump()),
            report=report,
            facts=[("Print box", describe(volume_name_of(params)).replace("\u00d7", "x"))],
        )
        out = Path(args.output or ROOT / "out" / f"{gen.id}-views.png")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(png)
        print(f"Wrote {out}  (checks: {report.summary()})")
        return 0

    issues = validate(mesh, build_volume=safe_size(volume_name_of(params)), **gen.check_options(params))
    for issue in issues:
        print(f"{issue.severity.upper()}: {issue.message}")
    if has_errors(issues):
        return 1
    out = export_stl(mesh, args.output or ROOT / "out" / f"{gen.id}.stl")
    print(f"Wrote {out}  ({len(mesh.faces)} triangles, volume {mesh.volume / 1000:.1f} cm3)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
