# Vase Maker (v0.2.0)

A hollow vase: a surface of revolution with a choice of silhouette, optional ribs and twist,
a solid floor and a flat base.

## Parameters

| Parameter | Range | Meaning |
|---|---|---|
| `profile` | bulb, cylinder, tapered, amphora, bottle, hourglass | Silhouette (see below) |
| `height_mm` | 40 to 90 | Overall height (the whole vase must stay inside 170 × 140 × 90 mm) |
| `base_radius_mm` | 15 to 100 | Radius at the bottom |
| `neck_radius_mm` | 10 to 100 | Radius at the top |
| `bulge_mm` | -15 to 40 | Extra radius at the belly (bulb, amphora); waist depth for hourglass (uses the absolute value) |
| `wall_mm` | 0.8 to 6 | Wall thickness, measured square to the wall (slanted walls and rib flanks are compensated) |
| `floor_mm` | 1.2 to 15 | Floor thickness |
| `ribs`, `rib_depth_mm`, `twist_deg` | 0 to 24, 0 to 8, -360 to 360 | Vertical ribs, their depth, and total twist over the height |
| `segments`, `rings` | 24 to 360, 20 to 400 | Mesh resolution around and along the vase |

Profiles: **bulb** smooth base-to-neck curve with a mid-height bulge; **cylinder** straight sides
(neck and bulge ignored); **tapered** straight cone from base to neck; **amphora** low belly;
**bottle** full-width body with a gentle shoulder up to the neck; **hourglass** waist at mid-height.

Combinations that leave less than 1 mm of inside radius are refused with a "Too narrow" message.

## Presets (`presets.json`)

classic, ribbed-cylinder, twisted-tulip, amphora, tall-bottle, bud-vase, hourglass-twist,
tapered-ribbed, fluted-column. Every preset passes `validate()` with no errors or warnings
(checked by the tests). **None has been test-printed yet.**

## Print tips

- 0.4 mm nozzle, 0.2 mm layers, 3 walls; PETG or PLA. Walls of 1.6 mm are 4 lines wide.
- Not watertight for flowers: use a glass insert or seal the print.
- Presets are designed to need no supports (no surface leans past 45 degrees). Changing
  `bulge_mm` or the radii a lot can add overhangs; `validate()` warns when it happens.
- Strongly twisted, deep ribs need enough `rings` (about one per 2 mm of height) and `segments`
  (about 6 per rib). With too few, the mesh aliases and `validate()` reports a `thin_wall` error.
