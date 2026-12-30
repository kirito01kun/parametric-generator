# Vase Maker (v0.5.0)

A hollow vase: a surface of revolution with a choice of silhouette and cross-section, optional
ribs, flutes, ripples and twist, a solid floor and a flat base.

## What it makes

A vase is a surface of revolution, **profile curve x modulation**, with a hollow interior, a thick floor and a flat base.
Outer surface: `R(t, theta) = profile(t)`, plus ripples, then an optional polygon cross-section, plus ribs, minus flutes. The inside is the outer
surface moved inward by `wall_mm` measured square to the wall (a numeric slope factor, capped at 3), with a solid floor of `floor_mm`.
It uses the `tall` print box by default (`wide` is a choice) and returns one closed mesh. The lip is flat; there is no drain hole.

## How it is built

1. Sample the height (rings) and the angle (segments); the mesh is made denser automatically where an effect needs it (see Print tips).
2. Compute the outer radius `R(t, theta)` from the profile and the effects, as above.
3. Compute the inner radius by offsetting inward by `wall_mm` square to the wall; refuse the vase with a "Too narrow" message if less than 1 mm of inside radius is left.
4. Triangulate the outer surface, the inner surface, the lip ring and the floor; stitch them into one closed mesh.
5. The checks (`validate()`) run on every build; the size check refuses anything wider or taller than the chosen box allows.

## Parameters

| Parameter | Range | Meaning |
|---|---|---|
| `build_volume` | tall, wide | Print box the vase must fit: `tall` 100 × 150 × 180 mm (default) or `wide` 180 × 150 × 100 mm (a vase lying on its side is not an option; wide is for squat shapes). Decides the limits below |
| `profile` | bulb, cylinder, tapered, amphora, bottle, hourglass, custom | Silhouette (see below). `custom` uses `profile_points` |
| `style_mode` | whole, parts | Only for `custom`. `whole`: the surface settings below apply to the whole vase. `parts`: every stretch of the curve between two points has surface settings of its own (`parts`) |
| `parts` | 3 to 7 entries | Only for `style_mode=parts`: one entry per part (points - 1), each with `cross_section`, `corner_radius_mm`, `ribs`, `rib_depth_mm`, `twist_deg`, `flutes`, `flute_depth_mm`, `wave_amplitude_mm`, `wave_count`, `wave_phase_deg` (same limits as the whole-vase ones). Adding a point splits a part (both halves keep its settings), removing one merges two |
| `part_blend_mm` | 2 to 40 | Only for `style_mode=parts`: how far one part's look fades into the next, centred on each boundary (shortened if a part is too short for it) |
| `profile_points` | 4 to 8 points | Only for `custom`: the curve through the points `[height, radius]`. Height is a fraction of `height_mm` (first point 0, last point 1, at least 0.03 apart), radius 10 mm up to 47.5 (tall) or 72.5 (wide). In the app you drag the points; base/neck radius and bulge are hidden and ignored for `custom` |
| `height_mm` | 40 to 175 (tall) or 95 (wide) | Overall height (the whole vase must stay inside the safe size: 95 × 145 × 175 mm tall, 175 × 145 × 95 mm wide) |
| `base_radius_mm` | 15 to 47.5 (tall) or 72.5 (wide) | Radius at the bottom |
| `neck_radius_mm` | 10 to 47.5 (tall) or 72.5 (wide) | Radius at the top |
| `cross_section` | round, 3 sides to 12 sides | Round, or a regular polygon. The profile radius is the radius of the polygon's corners, so a polygon is never wider than the round vase with the same radii. One corner sits on the +X axis |
| `corner_radius_mm` | 0 to 30 | Rounds the polygon corners (ignored when round). 0 is sharp; large values approach a circle |
| `bulge_mm` | -15 to 40 | Extra radius at the belly (bulb, amphora); waist depth for hourglass (uses the absolute value) |
| `wall_mm` | 0.8 to 6 | Wall thickness, measured square to the wall (slanted walls and rib flanks are compensated) |
| `floor_mm` | 1.2 to 15 | Floor thickness |
| `ribs`, `rib_depth_mm` | 0 to 24, 0 to 8 | Smooth vertical ribs (bumps that stand out and in) and their peak-to-valley depth |
| `flutes`, `flute_depth_mm` | 0 to 36, 0 to 6 | Vertical round-bottomed grooves cut into the wall, with flat lands between them. They only cut inwards, so they never make the vase wider |
| `wave_amplitude_mm`, `wave_count`, `wave_phase_deg` | 0 to 5, 1 to 20, 0 to 360 | Horizontal ripples: how high they stand out (0 = none), how many fit in the height, and where they start |
| `twist_deg` | -360 to 360 | Total twist over the height. Turns polygon corners, ribs and flutes (a round, smooth vase shows no twist) |
| `segments`, `rings` | 24 to 360, 20 to 400 | Mesh resolution around and along the vase |

Profiles: **bulb** smooth base-to-neck curve with a mid-height bulge; **cylinder** straight sides
(neck and bulge ignored); **tapered** straight cone from base to neck; **amphora** low belly;
**bottle** full-width body with a gentle shoulder up to the neck; **hourglass** waist at mid-height.

A vase that does not fit the chosen box is refused with a "Too tall" or "Too wide" message (the bulge and ribs count towards the width).
Combinations that leave less than 1 mm of inside radius are refused with a "Too narrow" message.

## Styling a custom vase part by part (v0.5)

With `profile=custom` and `style_mode=parts`, each stretch of the curve between two points is a *part* with its own cross-section,
ribs, flutes, ripples and twist. The look of every part is worked out over the whole height as for a whole vase (`R_k`), and the parts
are cross-faded with smoothstep weights `w_k(t)` over `part_blend_mm` around each boundary, so there is never a step in the wall:
`R = sum_k w_k * R_k`. A part's `twist_deg` is the twist over that part and adds to the parts below it (ribs of the same count carry on
across a boundary), and a part's ripples are counted over that part. The width check blends the same way, so ripples that would
be too wide on the wide part are refused while the same ripples on a narrow part are fine. With `style_mode=whole` nothing changes.

## The custom profile

`profile=custom` joins your control points with a smooth monotone cubic (`core/parametric_generator/curves.py`): the curve goes
through every point and never swings past the points next to it, so the radius limit on the points is a limit on the vase. The
web app edits the points in a draggable curve editor and shows the same curve (`web/src/curve.ts`). A curve that makes the inside
too narrow or the vase too wide is refused with a message, like every other shape.

## Presets (`presets.json`)

classic, ribbed-cylinder, twisted-tulip, amphora, slim-bottle, bud-vase, hourglass-twist,
tapered-ribbed, fluted-column, and (v0.3) hex-tower, triangle-twist, octagon-vase, square-flutes,
fluted-urn, ripple-column, ripple-bottle, ripple-twist, and (v0.4, drawn with the curve editor) swan-neck and ogee-urn, and (v0.5, styled part by part) banded-urn. Every preset passes `validate()` with no errors or warnings
(checked by the tests). **Two vases have been test-printed and printed fine (reported 2026-12-29); the others have not.**

## Print tips

- 0.4 mm nozzle, 0.2 mm layers, 3 walls; PETG or PLA. Walls of 1.6 mm are 4 lines wide.
- Not watertight for flowers: use a glass insert or seal the print.
- Presets are designed to need no supports (no surface leans past 45 degrees). Changing
  `bulge_mm` or the radii a lot can add overhangs; `validate()` warns when it happens.
- Effects stack. Waves, ribs and flutes all add to the width or cut into it; the width check counts ripple crests and rib crests.
- Steep ripples (tall and close together) overhang more than 45 degrees and `validate()` warns. Roughly: keep `wave_amplitude_mm` x `wave_count` under about 10 for a 90 mm vase.
- Grooves closer than about 5 mm and deeper than about 2 mm leave the wall too thin; the checks block that export.
- The mesh is made denser automatically where an effect needs it: 8 points per flute, a point on every polygon corner, 12 rows per ripple. So these effects never look faceted, whatever `segments` and `rings` say (more triangles, bigger file).
- Strongly twisted, deep ribs need enough `rings` (about one per 2 mm of height) and `segments`
  (about 6 per rib). With too few, the mesh aliases and `validate()` reports a `thin_wall` error.

## Tests

`generators/vase/tests/` covers each profile and effect, the parameter extremes, the size limit for both boxes, the custom curve, part-by-part
styling (a single part is bit-for-bit the same as the whole vase), and that every preset passes the checks without errors or warnings.
Volumes and widths are compared with hand calculations where there is one.

## Status and ideas

Finished for now. Two vases have been test-printed and printed fine (2026-12-29); the other presets have **not** been, and that is the one thing left before a preset is called sellable.
Ideas that were never built, kept here so they are not lost: `lip_radius_mm` and `lip_thickness_mm`; a `rib_profile` choice (round, sharp, sine);
a vase-mode-friendly option that sets the wall to a multiple of the line width (today the print advice only tells you whether the shape suits vase mode);
`drain_hole_mm`; a `foot_ring` that lifts the base slightly; a `watertight_insert` liner for real flowers; a Voronoi or cell texture; a `resolution`
preset (the `segments` and `rings` settings do this for now) and a `seed` for random textures.
