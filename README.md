# Parametric Generator

A toolkit that turns a handful of parameters into print-ready, watertight STL files for FDM printers, with a web app for
live preview, checks and export. Each kind of object is a *generator*: a small plugin in `generators/<id>/` with its own settings,
presets and documentation. Built so people and AI agents can add generators without stepping on each other.

## Generators

| Generator | Folder | Status | What it makes |
|---|---|---|---|
| **Vase Maker** | [`generators/vase`](generators/vase/README.md) | v0.5.0, finished for now (presets not test-printed yet) | Hollow vases: six silhouettes or a drawn curve, polygon cross-sections, ribs, flutes, ripples, twist, styled part by part |
| **Cookie Cutter Library** | [`generators/cookie_cutter`](generators/cookie_cutter/README.md) | v0.1.0 built: 104 shapes in nine categories, shape browser, packs; not test-printed yet | A library of fixed cookie-cutter shapes, made into printable cutters at any size and sold in packs |
| **Picture frame** | [`generators/frame`](generators/frame/README.md) | v0.1.0 built: ten presets, flat or shaped front; not test-printed yet | Flat frames for photos that slide into a pocket |
| **Snack pot with lid** | [`generators/snack_pot`](generators/snack_pot/README.md) | v0.1.0 built: nine presets, pot and lid as two shells; not test-printed yet | Pots with lids |

Each generator's README lists its parameters, presets, print tips and status. New ones follow `docs/adding-a-generator.md`.

## What the app does for every generator

- **Settings form built from the generator's schema**, so a new generator needs no UI code.
- **Live 3D preview** with the print bed and the model's size.
- **Checks** before export: watertight, wall thickness, overhangs, bed contact and size (`docs/architecture.md`, section 4). Export is blocked on errors.
- **Print estimate**: time, filament and cost, fitted to a Bambu Lab A1 mini (`docs/decisions/0012-a1-mini-profile-and-calibrated-estimates.md`).
- **Print advice**: supports, a better orientation, and whether it can print in vase (spiral) mode. Advice only, it never blocks anything.
- **Presets with pictures**, and **My designs**: your own saved settings (`designs/<generator>/*.json`).
- **Downloads**: the STL and a views image (the model from every direction, with its measurements).
- **Printer profiles** in `config/printers.json`: build volumes, nozzle, layer height, material and print speeds. Models may come within 2.5 mm of every side of the box: at most 175 × 145 × 95 mm wide, or 95 × 145 × 175 mm tall (`docs/decisions/0014-print-envelope-and-margin.md`).

Everything is in millimetres, Z-up, with the model sitting on Z = 0.

## Getting started

Python 3.10+ and Node:

```bash
pip install -r requirements.txt     # or: make py-setup
python -m pytest                    # or: make test
python cli/main.py list
python cli/main.py export vase --preset twisted-tulip -o out/tulip.stl
python cli/main.py export vase --set height_mm=150 --set ribs=10 -o out/custom.stl
python cli/main.py collage vase --preset twisted-tulip -o out/tulip-views.png
python cli/main.py printers         # the printer profile in use
```

The web app (two terminals, from the project root):

```bash
make api-dev                         # terminal 1: API on http://localhost:8000 (docs at /docs)
cd web && npm install && npm run dev # terminal 2: UI on http://localhost:5173
```

`npm test` runs the UI tests and `npm run build` type-checks and builds. The sidebar lists every generator the API finds in `generators/`.

## Where to read more

| You want to | Read |
|---|---|
| Understand how it fits together | [`docs/architecture.md`](docs/architecture.md) |
| Add a generator | [`docs/adding-a-generator.md`](docs/adding-a-generator.md) and [`docs/generator-readme-template.md`](docs/generator-readme-template.md) |
| Know the rules for AI agents and contributors | [`AGENTS.md`](AGENTS.md) |
| Pass the project back and forth as a zip | [`docs/collaboration.md`](docs/collaboration.md) and [`tools/README.md`](tools/README.md) |
| Know why something is the way it is | [`docs/decisions/`](docs/decisions/README.md) |
| Sell prints or files | [`docs/selling-notes.md`](docs/selling-notes.md) |

## Goals and non-goals

**Goals**
- Generate **valid, printable STL** from parameters (FDM).
- Make every generator a small, self-contained **plugin** with a strict contract.
- Build the **web UI from each generator's parameter schema**, so adding a generator never requires UI code.
- Make quality **automatic**: checks and tests guard every change.
- Keep the workflow friendly to **AI agents**: clear conventions, small tasks, tests as the judge.

**Non-goals (for now)**
- A general-purpose CAD program (sketcher, constraint solver, assemblies).
- Freeform sculpting or mesh editing.
- User accounts, payments or a marketplace (selling happens on external platforms).

## Not built

Planned earlier and dropped when the vase was finished (`docs/decisions/0013-docs-per-generator.md`); each can be picked up again as a feature:
comparing two designs side by side, exporting and importing a design as one file with a shareable link,
batch export of size variants with listing images and a license template, a `POST /validate` endpoint for third-party STLs,
CI and linting, and property tests.

## Next

1. **Cookie cutter library** (`generators/cookie_cutter`): built (decision `docs/decisions/0017-cookie-cutter-library.md`). Next: **print a few cutters and use them on dough**,
   then draw your own shapes (the real value of the library), add them to `shapes/library.csv`, and make the first pack with `python cli/main.py pack cookie_cutter`.
   Not built yet: shapes with holes (letters, numbers), a stamp insert, a plate packer.
2. **Built, not test-printed:** the snack pot with lid (`generators/snack_pot`, decisions 0015 and 0018) and the picture frame (`generators/frame`, decision 0019). **Print one of each before adding anything:** the snack pot's lid fit (print the lid alone at three `clearance_mm` values) and the frame's 91 mm bridge over the open edge (0019).
