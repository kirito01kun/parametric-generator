# Snack Pot with Lid (v0.1.0)

A small pot and a lid that presses onto it, for snacks, sweets, screws or trinkets. Round, square, hexagonal or octagonal, straight or flared.

## What it makes
A pot (a solid floor and a wall, straight or widening towards the rim) and its lid (a disc with a short, hollow plug that presses into the
pot's mouth, and a lip you can lift it by). Typical sizes: 40 to 110 mm wide and 35 to 130 mm tall. **Not covered (yet):** a hinged or screw lid,
a handle or knob, a lid that overlaps the pot from outside, patterns on the wall, a divided pot, food-safe claims (see Print tips).

## Parts and print box
The pot and the lid are **two closed shells in one mesh**, standing side by side on the bed with `layout_gap_mm` between them
(docs/decisions/0015, 0018). `print_part` can also give only the pot or only the lid, to print them in separate runs.

- Each shell is checked against the print box **on its own**: the pair may be wider than the box (the slicer, or you, places the lid). By default the pair lies along
  the longer free side of the box (X in `wide`, Y in `tall`), centred on the bed. With the default settings the pair fits the `wide` box together (152 mm of 175).
- `build_volume` defaults to `wide` (175 x 145 x 95 mm largest part), which suits pots up to 95 mm tall. Use `tall` (95 x 145 x 175) for a tall canister (up to 175 mm).
- The pot is shown upright. **The lid is shown the way it prints: upside down**, its top face on the bed and the plug standing up, so neither part needs supports
  and the top of the lid is as smooth as the bed. Turn it over to close the pot.

## Parameters
| Parameter | Range | Meaning |
|---|---|---|
| `build_volume` | from the printer profile | The print box each part must fit (checked part by part) |
| `print_part` | both, pot, lid | Both side by side, or one of them |
| `shape` | round, square, hexagon, octagon | Outline of the pot and the lid. A flat face is centred on +X (a square sits square to the axes) |
| `corner_softness` | 0 to 1 | Only for polygons (`show_when`): 0 sharp corners, 1 a circle (blends the outline towards the circle through its corners) |
| `width_mm` | 30 to 140 (capped by the box) | Width of the pot at the rim: the diameter, or **across the flats** for a polygon |
| `height_mm` | 25 to 175 (capped by the box) | Height of the pot (the lid sits in its mouth; it is lower) |
| `taper_mm` | 0 to 30 | How much narrower the base is than the rim, on each side (0 = straight walls) |
| `wall_mm` | 0.8 to 4 | Wall of the pot, measured square to the wall (1.6 = four lines of a 0.4 mm nozzle) |
| `floor_mm` | 1 to 6 | Floor of the pot |
| `lid_thickness_mm` | 1.2 to 6 | Disc of the lid |
| `lid_overhang_mm` | 0 to 6 | How far the disc sticks out past the pot's wall: a lip to lift the lid by |
| `plug_height_mm` | 2 to 15 | How deep the plug goes into the pot |
| `plug_wall_mm` | 1 to 4 | Wall of the plug (it is a hollow ring) |
| `clearance_mm` | 0.05 to 0.8 | Gap between the plug and the inside of the pot, each side. **Tune this for your printer** (below) |
| `layout_gap_mm` | 3 to 30 | Space between the pot and the lid in the file |
| `segments` | 48 to 240 | Points around the outline; raised so that every polygon corner is a point |

Refused with a message: a base narrower than 24 mm ("The base would be only ..."), a wall that leans out more than 40 degrees ("Too flared"), a pot
less than 6 mm deeper than the plug ("too low for its lid"), a plug whose inside would be narrower than 16 mm ("too narrow"), and a pot or lid that does not fit the
chosen box ("The pot/lid would be ...").

## How it is built
Both parts are solids of revolution of a (radius, height) profile (`geometry.py`): at every angle the radius is multiplied by the outline's `shape_factor` (1 for round,
the polygon's distance to its edge otherwise, corners at 1). Sizes given across the flats are divided by the smallest `shape_factor` to get the corner radius, so
a 64 mm hexagon is 64 mm across the flats. Points on the axis are single vertices, so there are no zero-area triangles.

- **Pot:** outside from the base radius at z = 0 to the rim radius at the height; the inside is the outside moved in by `wall_mm / cos(lean)` (the wall stays `wall_mm` thick square to a flared wall), from `floor_mm` up.
- **Lid:** disc of the rim radius + `lid_overhang_mm`; on it a ring whose outer face is the pot's inside at the rim minus `clearance_mm`. **Both faces of the ring lean inward with height at
  the same rate as the pot's wall**, so the plug does not touch a flared wall as it goes in and keeps its thickness. The tip's outer edge is rounded off 0.8 mm (or half the plug wall) so it finds the opening.
- Each shell is closed and has outward normals; the two are joined without sharing vertices.
- Do not break: the plug leaning with the wall (test `test_the_plug_follows_a_flared_wall_so_it_never_touches_it`), and one point on every polygon corner.

## Presets (`presets.json`)
None has been test-printed.
- `classic-round`: the defaults, 70 mm round, 60 mm tall, slightly flared.
- `mini-trinket`: 42 mm, thin walls (1.2 mm), a pot for rings and beads.
- `tall-jar`: 60 mm wide, 90 mm tall (the tallest in the `wide` box).
- `wide-bowl`: 110 mm wide, 42 mm tall, flared; the pair is wider than the box (each part fits).
- `flared-cup`: 80 mm, strongly flared walls (18 mm taper).
- `square-tin`, `hex-box`, `octagon-jar`: the polygon shapes with softened corners.
- `tall-canister`: 80 mm wide and 130 mm tall in the `tall` box; the pair lies along Y.

## Print tips
- **Pot upright, lid as shown (upside down). No supports needed** in any preset: the steepest overhang is the plug's outer face leaning in by the pot's taper (at most 40 degrees).
- **The fit is the thing to tune.** `clearance_mm` 0.25 is a starting point for a 0.4 mm nozzle at 0.2 mm layers with a well-calibrated printer. Print the lid alone (`print_part=lid`) with 0.15, 0.25 and 0.35 first.
  Tight and still moves: raise it; falls out: lower it. Dimensional accuracy of round holes depends on your printer (and on "elephant foot" on the first layers: a small chamfer in the slicer helps).
- 4 perimeters (1.6 mm walls), 3 to 4 top and bottom layers; PETG or PLA. A plain printed pot is **not food-safe** by itself (layer gaps hold bacteria; some filaments are not food grade): line it with a bag, or keep to dry sealed snacks, and do not put it in the dishwasher.
- The print time and weight shown in the app come from the general estimate, **not fitted to this generator**: slice a sample before trusting them (docs/adding-a-generator.md section 6).

## Tests
`tests/test_snack_pot_geometry.py`: the shape factor and polygon extents, the revolve (a cylinder against the hand-calculated 360-gon volume), the pot volume and the lid volume against hand
calculations, the clearance at the rim and along a flared wall (the plug never touches), the wall thickness square to a flared wall, width across the flats, the layout (gap, centring, the longer side of the box),
the part-by-part size rule (a pair wider than the box passes, a lid that is too wide is refused), every refusal message, the extremes of every parameter for every shape, determinism, and every preset (clean pair, no warnings).
`core/tests/test_validate_shells.py` checks the per-shell size rule in `validate()`.

## Status and ideas
Built and unit-tested; **not test-printed**; no estimate fitted. Ideas not built: a knob or a finger notch (a notch needs a cut-out in the lip, a knob needs the lid printed the other way up), a snap ridge on the plug,
a stackable pot (the base fitting the next lid's plug), a divider, a window lid, engraved text on the lid, a pack for `cli pack` (needs the licence text).
