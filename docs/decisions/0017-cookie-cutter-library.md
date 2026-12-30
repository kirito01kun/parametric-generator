# 0017: The cookie cutter library, per-generator checks and per-generator estimates

Date: 2026-12-24. Status: accepted and built (`generators/cookie_cutter` v0.1.0). Follows the design brief that was in `generators/cookie_cutter/README.md`.

## Context
The next product is a large library of fixed cookie-cutter shapes (no parameters needed beyond size), sold as printable files in packs. A prototype showed the geometry is easy and cheap,
and showed three gaps in the project: the checks flag a deliberately thin cutting edge, vase-mode advice makes no sense for a cutter, and the print estimate (fitted to vases and solid
blocks) was far off for thin rings.

## Decisions (the brief's seven questions, answered with its recommendations unless noted)
1. **One registry generator, `cookie_cutter`, with a `shape` choice.** The library is data (`shapes/library.csv` plus one SVG per shape), not code, so preview, checks, estimate, views image,
   gallery and API work unchanged. A generator may declare a `library` (`entries()`, `image_path()`); the API serves it at `/api/generators/<id>/library` and `.../image`.
2. **A shape browser in the app.** A string parameter marked `widget: "library"` is shown as a picture grid with search and category buttons (`web/src/components/LibraryBrowser.tsx`).
3. **Per-generator checks.** `Generator.check_options(params)` returns settings for `validate()` (`min_wall_mm`, `overhang_limit_deg`, `overhang_min_area_mm2`, `min_bed_contact_mm2`);
   unknown names are refused. `Generator.skip_advice` lists advice codes that do not apply. The report carries the options (`check_options`) and the checks panel says "This design is checked
   with its own limits: ..." so a loosened check is never silent. The cutter allows walls down to 80 % of its edge. The frame brief's overhang question can be answered the same way.
4. **New dependencies:** `shapely`, `mapbox-earcut`, `manifold3d`, `svgelements` (in `requirements.txt`; wheels exist for Windows, macOS and Linux).
5. **Sizes and sale.** Files only for now. The presets are the sizes a set is sold in: `small` 50, `medium` 70, `large` 90 mm. `cli pack` makes any set of shapes at any sizes
   (`--sizes`), with listing sheet, pictures and print guide, zipped repeatably. No plate packer yet (printed cutters are not sold).
6. **Holes and letters left out of version 1.** The library checks refuse an outline with holes or separate pieces.
7. **The shapes are made by formula** (`make_formula_shapes.py`: circles, ellipses, polygons, curves), so they are original work, each with its provenance row. Version 0.1.0 ships **104 shapes in nine categories**
   (shapes, seasonal, flowers-nature, animals, food, objects, stars-hearts, party-baby, transport): 51 first, 53 added after. Every shape was looked at on a contact sheet, not only checked by program.
   Thirteen attempts were dropped: a butterfly (a blob after three tries), a mouse head (a round head with two large round ears is too close to a trademarked silhouette), and a snowflake, dog, pig,
   whale, bee, ladybug, swan, strawberry, present, dress and flame (none read as what they were meant to be). Letters and numbers wait for bridges: half an alphabet does not sell.

## Other decisions
- **`size_mm` is the cookie** (the inside of the ring), so the cutter is `2 x (wall + flange)` larger. The long side lies along X. Too big is refused with the largest size that fits (rounded down).
- **Mirror rule:** the picture shows the cookie as seen on the dough; the printed cutter is its mirror image, because a cutter is pressed in upside down. SVG coordinates are used as they are.
- **Inside corners are rounded by 0.8 mm** in the geometry. Without it a razor notch (the 12-scallop circle) left a wall of 0.17 mm.
- **Library checks** per shape: one polygon, valid, no holes, not more than 5:1, no neck thinner than 3 mm at 50 mm (both by area lost and by an opening that would split the shape).
- **The estimate is calibrated per printer and per generator.** `Printer.generator_settings` (in `config/printers.json`) replaces chosen `print_settings` for one generator id; `estimate(mesh, printer, generator_id)`
  uses them and reports `calibrated_for`. The A1 mini's `cookie_cutter` values (flow 11.5 mm3/s, 1.65 s per layer, 0.16 s per turn, 230 s start) were fitted to **90 real slices**.
- Test file names must be unique across the project (pytest uses base names here), so the cutter's are `test_cookie_*`.

## Evidence
All 104 shapes slice in OrcaSlicer with Bambu's A1 mini profiles (`generators/cookie_cutter/tests/data/a1mini_cutter_slicer_reference.json` holds the numbers). Estimate against 90 slices (the first 51 shapes at 70 mm and 18 of them at 50 and 90 mm), which it was fitted to:

| | Before (vase settings) | After (cutter settings) |
|---|---|---|
| Time, median error | 26 % | 2 % |
| Time, within 10 % | 26 of 90 | 87 of 90 |
| Time, worst | 166 % too high | 10 % |
| Weight, median / worst | 4 % / 6 % light | the same (about 4 % light, all within 8 %) |

Held out (each shape left out of its own fit): median 2.4 %, all 90 within 15 %. **On the 53 shapes added later and never used in the fit: time median 2.1 %, all within 8 %; weight about 4 % light.**
The reference file now holds all 143 slices.

## Limits and what is not done
- **Nothing has been printed or used on dough.** The geometry and estimate are checked against a slicer, not against plastic and a cookie.
- The fit covers shapes like these at 50 to 90 mm, flange 4 mm, height 16 mm (a very different kind of outline, such as very large solid-looking shapes, is a new test). Other wall, edge, height or flange settings are extrapolated.
- Real Bambu Studio will differ from OrcaSlicer by a few percent. Weight is about 4 % light.
- The food-contact wording is guidance, not legal advice. No licence terms are written for you: put them in `docs/pack-license.txt` and `pack` will include them.
