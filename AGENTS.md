# AGENTS.md

Rules for AI agents and contributors working on Parametric Generator.
Read `README.md` first (the overview), then `docs/architecture.md` for how it fits together, then the folder of the generator you are working on (`generators/<id>/README.md`). Why things are the way they are: `docs/decisions/`.

## Project in one paragraph
Parametric Generator turns parameters into print-ready STL files (FDM). Each
decoration type is a *generator* plugin. The web UI is built from each generator's
parameter schema, so adding a generator never needs UI code.

## Current state
Four generators exist: the **vase** (`generators/vase/`, finished, two vases test-printed fine), the **cookie cutter** (`generators/cookie_cutter/`, a library of fixed shapes), the **snack pot with lid** (`generators/snack_pot/`, a pot and a lid as two shells in one mesh) and the **picture frame** (`generators/frame/`, a flat frame with a pocket that the photo slides into, whose open edge is a long bridge: decision 0019). The cutter, the pot and the frame are built and unit-tested but **not test-printed**.
The shared tools are built: the contract and registry, printability checks, printer profiles (`config/printers.json`), print estimates, print advice, saved designs,
preset pictures, the views image, the API (`api/main.py`), the CLI (`cli/main.py`) and the web app (`web/`).
There are no milestones any more (`docs/decisions/0013-docs-per-generator.md`); the "M" numbers in older notes and code comments are history.
Work is one generator or one feature at a time. Where each kind of information lives: the project overview is `README.md`, the shared design is `docs/architecture.md`,
the rules for a new generator are `docs/adding-a-generator.md`, and everything about one generator (parameters, presets, print tips, status) is its own `README.md`.

## Commands
- `make api-dev` — run the API on http://localhost:8000 (start it before `make web-dev`)
- `make py-setup` — install Python dependencies (`pip install -r requirements.txt`)
- `make test` — run all Python tests (pytest)
- `make gallery` — draw the missing or out-of-date preset pictures (`GENERATOR=vase` by default)
- `python cli/main.py collage vase --preset twisted-tulip -o out/tulip-views.png` — the views image
- `python cli/main.py gallery vase` — draw the missing or out-of-date preset pictures in `gallery/vase/` (`--check` only lists them, `--all` redraws all)
- `python cli/main.py list` / `python cli/main.py export vase --preset twisted-tulip -o out/tulip.stl`
- `make web-setup` — install web dependencies
- `make web-dev` — run the UI on http://localhost:5173
- `make web-build` — type-check and build the UI
- `make web-test` — run the UI unit tests (vitest)
- `make share` — pack a clean zip to share (details in `tools/README.md`)
- `make apply ZIP=file.zip` — apply an updated zip to the project
- `make undo` — revert the last apply

## Adding a generator
Create `generators/<id>/` with `__init__.py`, `generator.py` (exposes `GENERATOR`, a subclass of
`Generator` with a Pydantic `Params` model), `presets.json` and `tests/`, then run `python cli/main.py gallery <id>` for the preset pictures. Copy the pattern from
`generators/vase/` (or `generators/cookie_cutter/` for a library of fixed designs). The registry and CLI find it automatically.
Test file names must be unique across the project (pytest here needs unique base names): prefix them with the generator, as `test_cookie_*.py` does.
A generator can state its own check limits (`check_options`), drop advice that does not apply (`skip_advice`), offer a `library` for the shape browser, and the printer profile can hold
estimate settings fitted to it (`generator_settings`): see `docs/adding-a-generator.md` section 6 and `docs/decisions/0017-cookie-cutter-library.md`.

## Rules
0. Every model must fit inside the print box with a 2.5 mm margin per side (largest model 175 × 145 × 95 mm `wide`, 95 × 145 × 175 mm `tall`, see `docs/decisions/0014-print-envelope-and-margin.md`). The box has variants (`core/parametric_generator/build_volume.py`, read from the active printer profile in `config/printers.json`, see `docs/decisions/0007-printer-profiles.md`; time/filament/cost estimates are in `estimate.py`, see 0008, and the shipped profile is the Bambu Lab A1 mini, whose speeds were fitted to real slices, see 0012 (`core/tests/test_estimate.py` checks it against `core/tests/data/a1mini_slicer_reference.json`; if you change the estimate or the profile numbers, that test must still pass); print-fit advice (supports, orientation, vase mode) is in `advice.py`, see 0009, and must stay advice only; saved designs (the person's own settings, `designs/`, `designs.py`) are user data: never commit generated design files or change their format without a decision note (0010); do not hard-code box sizes or names, and keep `wide` and `tall` in the file): `wide` 180 × 150 × 100 mm (safe size 175 × 145 × 95) and `tall` 100 × 150 × 180 mm (safe size 95 × 145 × 175); there is no other box. Parts that are printed side by side (pot and lid, `docs/decisions/0015-pot-and-lid-layout.md`) are each checked against the box on their own. A generator that is not tied to one shape adds a `build_volume` parameter (see `generators/vase/`; the vase defaults to `tall`) and marks its size parameters with `json_schema_extra={"limit_axis": ...}` so the form's slider maximums follow the choice; one without it uses `wide`. Keep parameter limits under the safe size so it cannot be exceeded; `validate()` reports `too_big` as an error (pass `build_volume=safe_size(name)`), and `core/tests/test_size_limit.py` checks every generator's defaults and presets against their own variant.
1. All geometry is in millimetres, Z-up, bottom of the model on Z = 0.
2. A generator returns one watertight, manifold mesh and is deterministic.
3. Do not change the generator contract (`docs/architecture.md`, section 3) without an issue and a decision note in `docs/decisions/`.
4. No new heavy dependencies without an issue.
5. Do not commit large binaries outside `gallery/`.
6. Keep pull requests small: one generator or one feature.
7. Keep the docs true: a change to a generator updates its `README.md` in the same change, and a change to shared behaviour updates `docs/architecture.md`.

## A pull request must include
- Code, tests, and a short note on what changed
- For generators: a preset file, the generator's own `README.md` (from `docs/generator-readme-template.md`), a row in the generator table of the project `README.md`, and the gallery pictures (`python cli/main.py gallery <id>`; `core/tests/test_gallery.py` fails while any is missing or out of date). Change a preset or bump the generator's version, then redraw
- A passing build (`make web-build` for UI changes)

## UI conventions
- The settings form is built only from the generator's JSON Schema (`web/src/schema.ts`). Supported: number/integer (with `minimum` and `maximum`), string `enum`, boolean, and the profile curve (an array of `[height, radius]` points with `json_schema_extra={"widget": "profile_curve", ...}`, see `docs/decisions/0004-profile-curve-editor.md`); every property needs a `default` and a `description`. `json_schema_extra={"show_when": {"profile": ["custom"]}}` shows a field only while another field has one of those values (a list of such objects shows it when any one holds). `widget: "part_styles"` (a list of small objects, one per stretch of a curve, with `curve_key`) gives the part-by-part settings: see `docs/decisions/0011-part-styles.md`. `api/tests/test_schema_form.py` checks this for every generator, so a new generator never needs UI code.
- Presets are `generators/<id>/presets.json`: name -> only the values it changes. Picking one in the UI sets the defaults plus those values (`web/src/presets.ts`); a preset is shown as active while the form equals it.
- Components live in `web/src/components/`, one per file. The part settings (`PartsEditor.tsx`, `web/src/parts.ts`) follow the curve: adding a point splits a part, removing one merges two (`syncParts`). The curve editor (`CurveEditor.tsx`) uses the same curve math as the generator: `web/src/curve.ts` is a port of `core/parametric_generator/curves.py`, and both tests check the same golden values. Change one, change the other.
- The 3D viewport (`components/ModelScene.tsx`) is loaded on demand. three.js cannot read CSS variables, so its colors come from `useSceneColors.ts`, which copies the theme tokens. The build volume is in `web/src/bed.ts`.
- Colors, spacing and type come from CSS variables in `web/src/styles.css`. Do not hard-code colors.
- Panels must show a helpful empty state, never a blank area.
- Keep keyboard focus visible and respect `prefers-reduced-motion`.

## Returning your work as a zip
If you were given the project as a zip (made by `tools/share_sync.py pack`) and you cannot push
to git, send your changes back as a zip so the owner can apply them with `share_sync.py apply`:

1. Keep the same top-level folder name and the same relative paths as in the zip you received.
2. Keep `.share-manifest.json` in the zip untouched. It lets the owner's tool see exactly which
   files you changed and protects their newer local edits.
3. Include the files you changed or created. Including untouched files is harmless but unnecessary.
4. To remove a file, list its path (one per line) in `DELETED.txt` at the project root of the zip.
   Renaming a file means: add the new path and list the old path in `DELETED.txt`.
5. Never include `node_modules/`, `dist/`, `.venv/`, caches, `.env` or keys, or exported model files
   (`.stl`, `.3mf`, ...). They are blocked on apply anyway.
6. Do not edit `tools/share_sync.py` unless the task is about that script.
7. In your reply, list the files you changed and how to test them.
