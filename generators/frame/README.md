# Picture Frame (design brief, not built yet)

A flat picture frame for a printed photo that slides into a pocket, printed in one piece on the A1 mini without supports.

> **Status: paused (2026-12-23), design brief only.** Work moved to the cookie cutter library (`../cookie_cutter/README.md`); this brief is kept so it can be picked up again. Nothing here is built. The numbers below are calculated from the print box (`docs/decisions/0014-print-envelope-and-margin.md`)
> and from `docs/adding-a-generator.md`; the choices marked **Decide** need an answer before the code is written. When they are settled, record them in
> a decision note and remove this banner.

## What it makes
A rectangular frame, 5 to 12 mm thick, lying flat. The photo slides into a pocket through one open edge and is held by a lip around the window.
For tabletop or shelf decoration and for gifts; the printed photo sizes people actually own (see the table below). Not covered: glass or acrylic covers,
mats, multi-photo collages, oval or round windows (ideas below).

## Parts and print box
- **One part, one closed mesh, `wide` print box** (safe size 175 × 145 × 95 mm). It is printed **face up**: the back on the bed, the lip last. The long side of
  the photo always runs along X (a portrait frame is the same object turned a quarter turn, so the generator never offers an "orientation").
- The thickness is far below the 95 mm limit, so **the footprint is the only limit**: outer size = photo + 2 × (`border_mm` - `lip_mm`) on each axis, and it
  must be at most 175 × 145 mm.
- No `build_volume` parameter: `tall` makes no sense for a flat frame. (**Decide**: confirm.)

### Which photos fit (lip 3 mm)
| Photo | Size (mm) | Widest border that fits | Note |
|---|---|---|---|
| 10 × 15 cm (4 × 6 in) | 152.4 × 101.6 | 14.3 | the common one; fits, with a narrow border |
| 9 × 13 cm | 130 × 90 | 25.5 | |
| A6 | 148 × 105 | 16.5 | |
| 13 × 13 cm (square) | 130 × 130 | 10.5 | limited by the 145 mm depth, not the 175 mm width |
| Instax Mini print | 86 × 54 | 47.5 | |
| Instax Square print | 86 × 72 | 39.5 | |
| Instax Wide print | 108 × 86 | 32.5 | |
| 13 × 18 cm (5 × 7 in), A5, 15 × 20 cm | 178 × 127 and up | none | do not fit the A1 mini bed at all |

## Parameters (proposed)
| Parameter | Range | Meaning |
|---|---|---|
| `photo_long_mm` | 40 to 160 | Long side of the photo (along X). The upper limit shrinks as the border grows |
| `photo_short_mm` | 30 to 130 | Short side of the photo (along Y) |
| `border_mm` | 8 to 47 | Visible width of the frame, from the edge of the window to the outer edge |
| `lip_mm` | 2 to 5 | How far the frame overlaps the photo (the window is the photo minus 2 × lip). Default 3 |
| `thickness_mm` | 5 to 12 | Total thickness. Default 8 |
| `back_mm` | 1.2 to 4 | Thickness of the back plate under the photo. Default 2 |
| `pocket_mm` | 0.6 to 4 | Height of the pocket: photo paper is about 0.3 mm, card 1 to 2 mm. Default 1.2 |
| `clearance_mm` | 0.2 to 1 | Extra room around the photo inside the pocket. Default 0.4 |
| `opening_side` | right, left, front, back | Which edge of the pocket is open. Default the short edge on the right (the top, once the frame stands in portrait) |
| `profile` | flat, chamfer, round, cove | Shape of the front of the border (the lip stays flat) |
| `corner_radius_mm` | 0 to 30 | Rounds the outer corners |

Refused with a message: a border too narrow to hold the pocket (needs at least `lip` + `clearance` + 3 mm of wall), a frame larger than 175 × 145 mm,
a pocket taller than the thickness leaves room for.

## How it is built (proposal)
Stack from the bed: back plate (`back_mm`), pocket (`pocket_mm`, open on one edge), front layer with the window (`thickness_mm` - `back_mm` - `pocket_mm`).
The window is the photo shrunk by `lip_mm` on every side; the pocket is the photo grown by `clearance_mm`. The wall around the pocket (the rim) is
`border_mm` - `lip_mm` - `clearance_mm`. The front profile is cut into the border from the outer edge to the window. One closed shell.

## Presets (proposed, none test-printed)
`photo-10x15`, `photo-9x13`, `a6`, `square-10`, `instax-mini`, `instax-square`, `instax-wide` with a plain border, plus a few with `chamfer`, `round` and
`cove` profiles and rounded corners. Each must pass `validate()` with no error.

## Print tips (expected)
0.20 mm Standard, Bambu PLA Basic, 2 to 3 walls, infill 15 to 20 %, back on the plate. The only unsupported part is the lip over the pocket: a bridge
of `lip_mm` (3 mm) over a gap of `pocket_mm`, which the A1 mini handles. Rough hand estimate for the largest frame (10 × 15 cm photo, 8 mm thick):
about 30 to 40 minutes and about 30 g; the real number comes from the estimator once it is built.

## Decide before building
1. **How the photo is held.** Recommended: the pocket with one open edge (one part, no glue, no supports beyond the 3 mm bridge). The alternatives are a
   rebate for glass with separate clips (more parts) or a plain border with the photo glued on.
2. **Standing or hanging.** Recommended: none in the first version. The frame's footprint fills the bed, so a stand cannot sit beside it; a stand would be a
   second run with a generator parameter such as `part = frame | stand` (see `docs/adding-a-generator.md`, "How many parts"), with pegs that fit holes in the back.
   Hanging holes through the front would show; a keyhole recess in the back needs a long bridge. (This differs from the pot and lid, which share a bed, 0015.)
3. **The overhang warning.** The lip is a flat ceiling over the pocket, so `validate()` reports an overhang and the advice mentions a little support. There is no
   bridge exemption, but since the cookie cutter (`docs/decisions/0017-cookie-cutter-library.md`) a generator can state its own check limits (`check_options`), and the report says so.
   Recommended: accept the warning for the first test print, then decide whether a 3 mm bridge deserves a looser `overhang_min_area_mm2`.
4. **What makes it worth selling.** The border is the only decoration in this brief (profiles and corners). Reliefs such as ribs, ripples or flutes along the
   border, scalloped or wavy outer edges, and a raised inner edge would need their own design; pick two for the first version, if any.
5. **Which presets** to ship and print first.

## Tests (to write)
Defaults and every preset build and pass `validate()` (the size check is automatic, `core/tests/test_size_limit.py`); outer size equals photo + 2 × (border - lip)
by hand calculation; the window and pocket sizes; the open edge really is open (a thin card can slide in: the pocket is connected to the outside on exactly one side);
refusals; determinism.

## Status and ideas
Not started. Ideas not in the first version: stand or hanging parts, glass cover and mat, multi-photo frames, oval or round windows, text on the border,
relief patterns shared with the vase effects.
