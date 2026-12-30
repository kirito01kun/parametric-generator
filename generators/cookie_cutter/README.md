# Cookie Cutter (v0.1.0)

A library of fixed cookie-cutter outlines (104 so far), each turned into a printable cutter at any size, with a command that makes whole packs of
files for selling. The shapes are drawings, not formulas: the work is in the library; the generator is the same for all of them.

## What it makes

A cutter is a thin wall that follows an outline, with a wider flange at the foot to press on and a thinned edge at the top that cuts.
The cookie is the **inside** of the ring, so `size_mm` is exactly the length of the cookie. The inner face is vertical; the outer face leans inward over
the top `taper_mm` until only `edge_mm` is left, so nothing overhangs. Sharp inside corners of the outline are rounded by 0.8 mm (a razor notch would
leave a wall thinner than the edge, and the dough would not fill it anyway).
Not covered: shapes with holes or several pieces (free-standing rings and loose parts, so letters such as `A` and `O` are out for now), stamps, detail
lines inside the cookie, handles.

**Mirror rule.** The picture of a shape shows the cookie as you will see it on the dough. A cutter is pressed in upside down, so the printed cutter
(flange on the plate, edge up) is the **mirror image** of the picture. This is intended. It matters for shapes that face one way.

## Parts and print box
One part, one closed mesh, in the `wide` print box (safe size 175 x 145 x 95 mm), printed upright with the flange on the plate and the cutting edge up.
The long side of the shape is always laid along X. The footprint is the cookie plus `wall + flange` on every side (about 10 mm more than `size_mm`),
and a size that would not fit is refused with the largest size that does. The cutter is 8 to 40 mm tall, far inside the 95 mm height.

## Parameters
| Parameter | Range | Meaning |
|---|---|---|
| `shape` | one library id | Which outline. The app shows a picture browser with search and categories instead of a drop-down |
| `size_mm` | 25 to 160 | Length of the longest side of the cookie. Default 70 |
| `height_mm` | 8 to 40 | Height of the cutter. Default 16 |
| `wall_mm` | 0.8 to 3 | Wall thickness. Default 1.2 (three printed lines) |
| `edge_mm` | 0.4 to `wall_mm` | Thickness of the cutting edge at the top. Default 0.6 |
| `taper_mm` | 1 to 6 | How far down the wall thins to the edge. Default 2 |
| `flange_mm` | 0 to 10 | Width of the flange at the foot, 0 for none. Default 4 |
| `flange_height_mm` | 1 to 4 | Thickness of the flange. Default 1.6 |

Refused with a message: an edge thicker than the wall, a cutter too short for its flange and taper, a footprint beyond the print box.

## The library
`shapes/library.csv` has one row per shape (`id, name, category, tags, source, author, license, added, notes`) and `shapes/<category>/<id>.svg` holds its outline.
Today: shapes 17, seasonal 17, flowers-nature 14, animals 12, food 11, objects 10, stars-hearts 9, party-baby 8, transport 6 (104 in all). **Every shape needs its `source`, `author` and `license` filled in**: that is
your evidence if a listing is ever challenged. All 104 are built by `make_formula_shapes.py` from circles, ellipses, polygons and curves (so they are original
work); the script owns the rows whose source starts with `formula:` and keeps every other row.

**Adding a shape.** Draw one closed outline in a vector editor (no holes, no separate pieces), save it as SVG (only the path geometry counts; colours and strokes are
ignored) into `shapes/<category>/<id>.svg`, add its row to `library.csv`, then run the tests: they check that the files and the rows match one to one, that provenance is
filled in, and that the outline is one clean polygon with no neck thinner than 3 mm at 50 mm, no self-crossing and no hole.
Do not trace characters, logos or brand shapes that belong to someone else (a round head with two big round ears is already too close to one: the mouse head was dropped
for that reason). A few shapes sit near protected emblems: do not sell the plus sign as a Red Cross or medical symbol. Open-licence artwork must allow commercial use without credit; note the URL in `source`.

## How it is built
`library.py` reads the SVG with svgelements (curves flattened to 1/500 of the drawing, transforms applied) and gives the outline as a shapely polygon.
`geometry.py` rounds the inside corners, grows the outline outward by `wall_mm` with round joins, takes the outline away, and stacks the pieces (flange, straight wall,
taper in 0.5 mm steps) as extruded polygons united into one closed mesh with manifold3d. A cutter builds in 0.1 to 2 s and has 8,000 to 20,000 triangles.

**Checks and estimate.** The cutting edge is thin on purpose, so the generator states its own check limit (`check_options`): walls down to 80 % of `edge_mm` instead of
0.8 mm; the checks panel says so. It switches off the vase-mode advice (`skip_advice`), because a one-line spiral would ignore the wall and the flange. The print estimate uses
settings fitted to this kind of object (`generator_settings` in `config/printers.json`, see `docs/decisions/0017-cookie-cutter-library.md`).

## Presets (`presets.json`)
`small` 50 mm, `medium` 70 mm and `large` 90 mm: the sizes a set is sold in. They change only the size; the shape stays as chosen. Pictures: `gallery/cookie_cutter/`.

## Packs and listings
```
python cli/main.py pack cookie_cutter --category animals --sizes 50,70,90 --images
python cli/main.py pack cookie_cutter --shapes heart,star-5 --sizes 70
```
Writes `out/packs/cookie_cutter-<category>/` (`stl/<id>-<size>mm.stl`, `views/<id>.png`, `listing.csv` with size, print time, weight, checks, source and licence per file, `README.txt`
print guide, and `LICENSE.txt` if you create `docs/pack-license.txt` with your own terms; this tool does not write licence terms for you) and a zip of it. File names come from the shape and
size and the zip has fixed timestamps, so running it again changes nothing that did not change. A shape or size that does not fit or fails a check is left out and named.

## Print tips
Flange on the plate, edge up, 0.20 mm layers, 2 to 3 walls, no infill needed (the part is all wall), no supports, do not scale in the slicer. On the A1 mini, Bambu PLA Basic: a
70 mm cutter takes about 15 minutes and 6 to 8 g (estimate; real slices of 90 cutters gave the numbers it was fitted to). The edge is 0.6 mm: let it cool before taking it off.
**Food contact:** printed plastic is porous and its layers hold dough and bacteria. Describe cutters for dough, play-dough, clay or fondant unless you use food-safe filament and say
how to clean them (hand wash, no dishwasher, no heat). Check what your market requires before saying "food safe": this is not legal advice.

## Tests
`generators/cookie_cutter/tests/`: the library files agree and every shape is a clean outline (`test_cookie_library.py`); the cookie inside is exactly `size_mm`, the wall, flange and
edge widths are measured on cuts through the mesh, no overhang, refusals and the largest size really fits, the mirror rule, every shape builds and passes a light check
(`test_cookie_cutter_geometry.py`); packs (`test_cookie_pack.py`); the estimate against 90 real slices (`test_cookie_estimate.py`). API tests are in `api/tests/test_api_library.py`.
The test file names are unique on purpose: pytest here needs unique base names.

## Status and ideas
**Built, not test-printed.** The geometry and numbers were checked on the mesh and against a real slicer (OrcaSlicer with Bambu's A1 mini profiles) but no cutter has been printed and
used. Print a few (a heart, a star, the gingerbread man, one with a pointed tip) and press them into dough before listing anything.
**Letters and numbers** need bridges first: A, B, D, O, P, Q, R and several digits have holes, and half an alphabet will not sell. Next: bridges for shapes with holes (letters, numbers), a stamp insert, a handle bar, a plate packer that lays several cutters on one print, more shapes (your own drawings first),
shapes that were tried and dropped as weak silhouettes (butterfly, mouse, snowflake, dog, pig, whale, bee, ladybug, swan, strawberry, present, dress, flame) can come back as better drawings.
