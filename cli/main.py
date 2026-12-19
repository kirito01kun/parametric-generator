"""Tiny command line interface.

    python cli/main.py list
    python cli/main.py export vase --preset twisted-tulip -o out/tulip.stl
    python cli/main.py export vase --set height_mm=180 --set ribs=10 -o out/custom.stl
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "core"), str(ROOT)]

from parametric_generator import registry  # noqa: E402
from parametric_generator.export import export_stl  # noqa: E402
from parametric_generator.validate import has_errors, validate  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Parametric Generator CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="list generators")
    ex = sub.add_parser("export", help="build a model and write an STL")
    ex.add_argument("generator")
    ex.add_argument("--preset", help="named preset from the generator's presets.json")
    ex.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="override a parameter")
    ex.add_argument("-o", "--output", help="output STL path (default out/<generator>.stl)")
    args = ap.parse_args()

    if args.cmd == "list":
        print("\n".join(registry.available()) or "No generators found.")
        return 0

    gen = registry.get(args.generator)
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
        mesh = gen.build(gen.Params(**values))
    except ValueError as err:
        sys.exit(f"Invalid parameters: {err}")

    issues = validate(mesh)
    for issue in issues:
        print(f"{issue.severity.upper()}: {issue.message}")
    if has_errors(issues):
        return 1
    out = export_stl(mesh, args.output or ROOT / "out" / f"{gen.id}.stl")
    print(f"Wrote {out}  ({len(mesh.faces)} triangles, volume {mesh.volume / 1000:.1f} cm3)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
