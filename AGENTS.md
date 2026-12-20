# AGENTS.md

Rules for AI agents and contributors working on Parametric Generator.
Read `README.md` first: it is the source of truth for architecture and roadmap.

## Project in one paragraph
Parametric Generator turns parameters into print-ready STL files (FDM). Each
decoration type is a *generator* plugin. The web UI is built from each generator's
parameter schema, so adding a generator never needs UI code.

## Current state
M0 (scaffold), M5 (schema-driven settings form), M1 (core contract and validation), M3 (empty UI shell), M6 (live 3D preview) and M7 (checks panel and export), M8 (vase modulations: polygon cross-sections, flutes, ripples) and M10 (profile curve editor), M9 (preset picker and gallery) and part-by-part styling of the custom vase are done. M2 (vase v0.2 with six profiles and nine presets) is done:
`core/parametric_generator/` (contract, registry, validate, export), `generators/vase/`,
`cli/main.py` and tests. `validate()` checks watertightness, degenerate faces, bed contact, wall thickness and overhangs
(see README section 5); the wall and overhang limits can be set per call. `api/main.py` (FastAPI) lists generators, schemas and presets, and the UI sidebar shows them (M4).
`GET /api/generators/{id}/schema?build_volume=` caps the size limits for a print box variant. `POST /api/generators/{id}/preview` returns a low-resolution binary mesh (`api/preview.py`) that the viewport draws with three.js. `POST /api/generators/{id}/check` returns the printability report (quick version, preview resolution), `.../export/stl` returns the STL after the full check (422 if it finds an error) and `.../export/collage` returns the views image (see `docs/decisions/0002-export-checks-and-views-image.md`). `GET /api/generators/{id}/presets/{name}/image` serves the gallery picture of a preset (`gallery/<id>/<name>.png`, drawn by `python cli/main.py gallery <id>`, see `docs/decisions/0005-presets-and-gallery.md`). `core/parametric_generator/report.py` (`check()`), `collage.py` and `gallery.py` do the work; the UI side is `web/src/useChecks.ts`, `useExport.ts` and `components/ChecksPanel.tsx`.
Work follows the roadmap in README section 11, one milestone per pull request.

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
`generators/vase/`. The registry and CLI find it automatically.

## Rules
0. Every model must fit inside the print box with a 5 mm margin per side. The box has variants (`core/parametric_generator/build_volume.py`, read from the active printer profile in `config/printers.json`, see `docs/decisions/0007-printer-profiles.md`; time/filament/cost estimates are in `estimate.py`, see 0008, and the shipped profile is the Bambu Lab A1 mini, whose speeds were fitted to real slices, see 0012 (`core/tests/test_estimate.py` checks it against `core/tests/data/a1mini_slicer_reference.json`; if you change the estimate or the profile numbers, that test must still pass); print-fit advice (supports, orientation, vase mode) is in `advice.py`, see 0009, and must stay advice only; saved designs (the person's own settings, `designs/`, `designs.py`) are user data: never commit generated design files or change their format without a decision note (0010); do not hard-code box sizes or names, and keep `wide` and `tall` in the file): `wide` 180 × 150 × 100 mm (safe size 170 × 140 × 90), `tall` 100 × 150 × 180 mm (safe size 90 × 140 × 170) and `full` 180 × 180 × 180 mm, the A1 mini's real volume (safe size 170 × 170 × 170). A generator that is not tied to one shape adds a `build_volume` parameter (see `generators/vase/`; the vase defaults to `tall`) and marks its size parameters with `json_schema_extra={"limit_axis": ...}` so the form's slider maximums follow the choice; one without it uses `wide`. Keep parameter limits under the safe size so it cannot be exceeded; `validate()` reports `too_big` as an error (pass `build_volume=safe_size(name)`), and `core/tests/test_size_limit.py` checks every generator's defaults and presets against their own variant.
1. All geometry is in millimetres, Z-up, bottom of the model on Z = 0.
2. A generator returns one watertight, manifold mesh and is deterministic.
3. Do not change the generator contract (README section 4) without an issue and a decision note in `docs/decisions/`.
4. No new heavy dependencies without an issue.
5. Do not commit large binaries outside `gallery/`.
6. Keep pull requests small: one milestone item or one feature.

## A pull request must include
- Code, tests, and a short note on what changed
- For generators: a preset file, a README entry and the gallery pictures (`python cli/main.py gallery <id>`; `core/tests/test_gallery.py` fails while any is missing or out of date). Change a preset or bump the generator's version, then redraw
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
