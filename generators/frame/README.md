# Picture Frame (v0.1.0)

A flat picture frame for a printed photo that slides into a pocket, printed in one piece without supports.

## What it makes
A rectangular frame, 5 to 12 mm thick, lying flat. The photo slides into a pocket through one open edge and is held by a lip around the window. For a shelf or a gift,
for the print sizes people own: 9 x 13, 10 x 15, A6, square, the Instax prints (presets below). **Not covered (yet):** glass or acrylic covers, mats, several photos, oval or
round windows, a stand or hanging holes, text on the border (ideas below).

## Parts and print box
- **One part, one closed mesh**, printed **face up**: the back on the bed, the front last. The long side of the photo runs along X; a portrait frame is the same object turned a quarter turn.
- **`wide` print box only** (safe size 175 x 145 mm, 2.5 mm from every side): there is no `build_volume` parameter, a tall box makes no sense for a flat frame.
  **The footprint is the only limit**: outer size = photo + 2 x (`border_mm` - `lip_mm`) on each axis. A frame that would not fit is refused and the message says the widest border that does.

### Which photos fit (lip 3 mm)
| Photo | Size (mm) | Widest border that fits | Preset |
|---|---|---|---|
| 10 x 15 cm | 152.4 x 101.6 | 14.3 | `photo-10x15` (border 14) |
| 9 x 13 cm | 130 x 90 | 25.5 | `photo-9x13` (20) |
| A6 | 148 x 105 | 16.5 | `a6` (16), `cove-a6` |
| 13 x 13 cm | 130 x 130 | 10.5 | (no preset: the depth of the box limits it) |
| 10 x 10 cm | 100 x 100 | 25.5 (long side) / 24.5 | `square-10` (22) |
| Instax Mini | 86 x 54 | 47.5 | `instax-mini` (30) |
| Instax Square | 86 x 72 | 39.5 | `instax-square` (28), `round-instax-square` |
| Instax Wide | 108 x 86 | 32.5 | `instax-wide` (24) |
| 13 x 18 cm, A5, 15 x 20 cm | 178 x 127 and up | none | do not fit the A1 mini bed |

## Parameters
| Parameter | Range | Meaning |
|---|---|---|
| `photo_long_mm` | 40 to 160 | Long side of the photo (along X). Must not be shorter than the short side |
| `photo_short_mm` | 30 to 130 | Short side of the photo (along Y) |
| `border_mm` | 8 to 47 | Visible width of the frame: from the edge of the window to the outer edge. Capped by the box |
| `lip_mm` | 2 to 5 | How far the frame overlaps the photo (the window is the photo minus this on each side). Default 3 |
| `thickness_mm` | 5 to 12 | Total thickness. Default 8 |
| `back_mm` | 1.2 to 4 | Back plate under the photo. Default 2 |
| `pocket_mm` | 0.6 to 4 | Height of the pocket: photo paper is about 0.3 mm, card 1 to 2 mm. Default 1.2 |
| `clearance_mm` | 0.2 to 1 | Extra room around the photo inside the pocket. Default 0.4 |
| `opening_side` | right, left, front, back | The edge the photo slides in through. Right and left are the short edges (a shorter bridge over the opening, see Print tips) |
| `profile` | flat, chamfer, round, cove | Shape of the front of the border (the lip stays flat) |
| `profile_mm` | 1 to 12 | Only for a shaped front (`show_when`): its size, measured in from the outer edge and down from the front |
| `corner_radius_mm` | 0 to 30 | Rounds the outer corners of the frame (the window stays square) |

Refused with a message: a border too narrow for the pocket's wall (at least 3 mm must be left beside the photo: border - lip - clearance), a front layer thinner than 1.6 mm (thickness - back - pocket),
a profile deeper than the front layer allows (1.2 mm stays at the outer edge) or wide enough to reach the window, a corner radius too big for the frame, a photo given with the short side first, and
a frame larger than the box (the message gives the widest border for this photo).

## How it is built
Three stacked layers with the same rounded outline, built from extruded 2D shapes (shapely) and united with manifold, as for the cookie cutters:
- **Back plate**, z = 0 to `back_mm`: solid.
- **Pocket layer**, `pocket_mm` high: the outline minus the pocket (the photo grown by `clearance_mm` on each side) and minus the **channel**: a strip the width of the pocket from the pocket to the outer edge on the open side. The pocket and the channel form one opening to the outside.
- **Front layer**, up to `thickness_mm`: the outline minus the window (the photo shrunk by `lip_mm` on each side). The front of the border can be shaped: the front is stacked from 0.2 mm slabs (the layer height), each with its outline moved in by what the profile needs at that height (`profile_height`): a chamfer is a straight slope, a round is a quarter circle tangent to the outer wall and the flat front, a cove is the hollow quarter circle. The profile never makes a face that leans downwards.
- Do not break: the open side must be open across the **full** width of the photo (test `test_the_widest_bridge_is_the_photo_width_on_the_open_edge`), and the window must stay the photo minus twice the lip.

## Presets (`presets.json`)
None has been test-printed. All fit the box, build one closed part and give exactly one warning: the overhang over the pocket (below).
`photo-9x13`, `photo-10x15`, `a6`, `square-10`, `instax-mini`, `instax-square`, `instax-wide` with a plain border; `chamfer-9x13`, `round-instax-square`, `cove-a6` with shaped fronts and rounder corners.

## Print tips
- 0.20 mm Standard, Bambu PLA Basic, 2 to 3 walls, infill 15 to 20 %, **face up: the back on the plate**. No supports, but **look at the bridges** (next point). About 50 minutes and 55 g for the default (general estimate).
- **The overhang warning is expected, and bigger than the brief thought.** The front layer is a ceiling over the pocket in two places: the 3 mm lip around the window (a short bridge, no problem), **and the whole front layer above the open edge:
  the photo slides in through a channel as wide as the photo (+ 0.8 mm), so the front layer there bridges 91 mm for a 9 x 13 frame on a short edge, or 131 mm on a long edge** (about 1600 to 2800 mm2 in total, the validator's overhang warning; the advice says supports would use about 0.6 g).
  The gap is only `pocket_mm` high, so it is a bridge, not an overhang with air below, and a 90 mm bridge is within what the A1 mini does with PLA. **Choose `opening_side` right or left (the short edges) and test print one frame** before deciding anything else. If the bridge sags, options are a
  thinner `pocket_mm`, slower bridging speed in the slicer, or a later version with a retainer instead of an open channel (decision 0019).
- Slide the photo in as a sheet of plain paper first to check the fit. Tight and it sticks: raise `clearance_mm`; the photo rattles or slides out: lower it.
- The finish on the front follows the layer lines of a chamfer, round or cove (0.2 mm steps); they are softest with a 0.12 mm layer or with an ironing pass.
- The print time and weight in the app come from the general estimate, **not fitted to this generator**: slice a sample before trusting them.

## Tests
`tests/test_frame_geometry.py`: outer size from the hand calculation, volume of a flat frame from areas and layer heights, the window and the pocket sizes, the open edge on exactly the chosen side (for all four) with no enclosed hole,
the lip on every side, layer heights, corner radius, the profile functions and the real front of the mesh against them (at several heights, for all three profiles), every refusal message, every preset (one closed part, no errors, only the bridge warning),
determinism, and the bridge span.

## Status and ideas
Built and unit-tested, **not test-printed**, no estimate fitted. Not built: a stand or hanging part (`part = frame | stand`, a second run), a glass cover and mat, several photos, oval or round windows, text on the border, relief patterns (ribs, ripples, scallops, a raised inner edge) on the border, a retainer for the open edge,
a `check_options` override of the overhang limit once a 90 mm bridge has been printed successfully.
