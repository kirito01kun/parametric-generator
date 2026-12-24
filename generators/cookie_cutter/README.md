# Cookie Cutter Library (design brief, not built yet)

A library of cookie cutters: hundreds of fixed shapes, each turned into a printable cutter, with sizes, pictures and listing files made in bulk.

> **Status: design brief.** Nothing here is built except a scratch prototype (`notes/outline_to_cutter_prototype.py`) that proves the geometry.
> Numbers marked *prototype* were measured with it on the A1 mini profile. The choices under **Decide before building** need an answer first;
> record them in a decision note (`docs/decisions/0017-...`) and remove this banner when they are settled.

## What it makes
A cutter is a thin wall that follows a 2D outline, with a wider flange at the foot to press on and a thinned edge at the top that cuts.
The shapes are **fixed designs, not formulas**: the work is the library (hundreds of outlines, their names, tags, sizes and pictures) and a pipeline that
turns any outline into a clean, printable STL. The same code makes one cutter for the app's preview and a whole pack for a listing.
Not covered in the first version: embossing stamps, cutters with detail lines inside, letters and numbers (they need bridges, see below).

## Parts and print box
- **One part, one closed mesh**, printed upright with the flange on the bed and the cutting edge up. `wide` print box (175 × 145 × 95 mm); a cutter is 10 to
  30 mm tall, so only the footprint matters. No supports: the outer face tilts inward as it rises, so nothing overhangs (*prototype*).
- The footprint is the cookie outline plus `2 × (wall + flange)` (about 10 mm with the defaults), so the largest outline is about **164 × 134 mm**.
- The generator is one entry in the registry, `cookie_cutter`, with the shape as a choice. That keeps the preview, checks, estimate, views image, gallery and
  API working without changes. Library growth is data, not code.

## Parameters (proposed)
The shapes need no parameters, but a few size settings are cheap and let one shape be sold as a set (small, medium, large).
| Parameter | Range | Meaning |
|---|---|---|
| `shape` | one library id | Which outline. With hundreds of entries the form needs a browser (grid of pictures, search, categories), not a drop-down |
| `size_mm` | 25 to 160 | Length of the longest side of the **cookie** (the inside of the cutter). Refused if the finished cutter would not fit 175 × 145 mm |
| `height_mm` | 8 to 40 | Height of the cutter. Default 16 |
| `wall_mm` | 0.8 to 3 | Wall thickness. Default 1.2 (three printed lines) |
| `edge_mm` | 0.4 to `wall_mm` | Thickness of the cutting edge at the top. Default 0.6 |
| `taper_mm` | 1 to 6 | How far down the wall thins to the edge. Default 2 |
| `flange_mm` | 0 to 10 | Width of the foot flange. Default 4 |
| `flange_height_mm` | 1 to 4 | Thickness of the flange. Default 1.6 |

## How it is built
1. Read the outline from its SVG: flatten the curves to a polygon (tolerance 0.05 mm), close it, keep holes as holes.
2. Scale it so the longest side is `size_mm`, centre it.
3. The ring is the outline grown outward by the wall (round joins) minus the outline, so **the cookie's size is exactly `size_mm`** and the inner face is vertical.
4. Stack slabs: the flange, the straight wall, then the taper to the edge. Unite them into one closed mesh.
5. Run the checks. A shape with a hole inside it (an `A`, an `O`, a ring) produces a second, free-standing ring: add **bridges** (low ribs at the foot,
   about 2 mm wide) that tie it to the outer wall, or refuse the shape.

*Prototype* (heart, star, flower at 70 mm, wall 1.2, edge 0.6, height 16): builds in 0.1 to 2 s, all watertight; 6 to 25 thousand triangles, except the flower with
81 thousand because of the stepped taper. Estimated print 19 to 28 minutes and 6.4 to 7.4 g each on the A1 mini profile. Needs three new libraries:
`shapely` (2D offsets), `mapbox-earcut` (triangulation) and `manifold3d` (union), plus `svgelements` to read SVG. All have wheels for Windows, macOS and Linux.
The taper should be built more cheaply before the library grows (fewer, taller steps, or a lofted taper).

## The library
- **Format.** One SVG per shape in `shapes/<category>/<id>.svg` (closed paths, one outline, holes allowed, no strokes, no text), and **one spreadsheet file**,
  `shapes/library.csv`, with a row per shape: `id, name, category, tags, source, author, license, added, notes`. CSV because hundreds of rows are easier to edit
  in a spreadsheet than in JSON, and the same rows feed the listings.
- **Checks on every shape**, run by the tests and when a shape is added: the outline is one closed polygon (plus holes), not self-crossing; the narrowest
  neck or gap is at least 2 mm (a thinner cutter feature will not print or cut); the sharpest inside corner is not tighter than the wall; holes get bridges;
  the file has a row, and the row has a file.
- **Where shapes come from** is the real bottleneck, not the code:
  1. *Families made by formula*, written as code that **creates library files** (stars of n points, polygons, scalloped circles, flowers with n petals, hearts,
     clouds, arches, speech bubbles, gears, leaves). Fast to produce dozens, all original.
  2. *Your own drawings* in a vector editor, exported as SVG. Original, and the most valuable for selling.
  3. *Traced silhouettes* of AI images or photos (a tracing tool turns them into paths). Possible, but check the licence and terms of the tool, make sure the
     result is not a copy of someone's work, and keep the original prompt or file.
  4. *Open-licence artwork* (public domain / CC0 only; anything that needs credit or forbids commercial use does not belong). Record the source URL in the CSV.
  5. *Letters and numbers* from a font whose licence allows commercial use of its outlines (check each font), with bridges added.
  Never trace characters, logos or brand shapes that belong to someone else, and keep `source` and `license` filled for every row: it is your evidence if a listing is challenged.
- **Size.** Aim for 30 to 40 good, test-printed shapes first and see what sells before drawing hundreds. Group them into packs (animals, holidays, flowers, shapes).

## Packs and listings
A script (`cli/main.py pack <category>`, to be written) makes, for each shape and size (for example 50, 70 and 90 mm): the STL, a views picture, and a row for
a listing sheet (title, tags, sizes, print time and weight from the estimate). It zips each pack with a short print guide and the licence text.
Output names come from the shape id and size so re-running changes nothing that did not change.

## Print tips (expected)
0.20 mm Standard on the A1 mini, Bambu PLA Basic, 2 to 3 walls, no infill needed (the part is all wall), flange on the plate, cutting edge up.
A 0.4 mm nozzle makes a 0.6 mm edge from one or two lines; sharper edges (0.4) cut better and break more easily. Print in PLA at 100 % of the file; do not scale in the slicer.
**Food contact:** printed plastic is porous and the layers hold dough and bacteria. Sell and describe cutters for dough, play-dough, clay and fondant unless you
use food-safe filament and say how to clean it (hand wash, no dishwasher, no heat). Check what your market (Morocco, the EU, the USA) requires before you promise
"food safe": this brief is not legal advice.

## Decide before building
1. **One generator or a separate tool.** Recommended: one registry generator `cookie_cutter` with a `shape` choice (see above), so nothing else in the app changes.
2. **How the app picks among hundreds of shapes.** The form's drop-down will not do. Recommended: a library browser (picture grid, search by name and tag, filter by
   category) shown when a generator declares a `library`, plus the existing preset pictures as thumbnails.
3. **Per-generator checks.** The cutting edge (0.6 mm) is flagged by the thin-wall check (limit 0.8 mm), and the frame brief needs a different overhang rule.
   Recommended: a small core change so a generator can state its check settings (`min_wall_mm`, `overhang_limit_deg`), with tests, as its own decision note.
4. **New dependencies.** `shapely`, `mapbox-earcut`, `manifold3d`, `svgelements`. Recommended: accept them and add them to `requirements.txt` with a note in the decision.
5. **Sizes sold.** One size per listing, or a set (for example 50, 70, 90 mm)? And do you also sell printed cutters (then a plate packer is needed) or only files?
6. **Islands and letters:** add bridges automatically, or leave such shapes out of version 1? Recommended: leave them out until the plain shapes sell.
7. **Which 30 shapes first**, and where each comes from (list them in the CSV before drawing).

## Tests (to write)
Every shape in the library builds, passes `validate()` with the cutter's check settings, and fits the box at every sold size (slow: run them in a separate job, or on
changed shapes only); the cookie inside the cutter is exactly `size_mm` long (hand calculation); the wall and edge widths measured on a slice match the settings; the CSV
and the SVG files match one to one; SVG reading handles curves, transforms and holes; the same shape and settings always give the same mesh.

## Status and ideas
Not started. Ideas not in the first version: a stamp insert that presses the same outline into fondant, detail lines inside the cookie, a handle bar across the top,
a plate packer that lays several cutters on one print, two-part cutters (outline + stamp), letters and numbers, size sets in one file.
