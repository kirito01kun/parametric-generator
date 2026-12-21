# 0014: The print envelope and the safety margin

Date: 2026-12-21. Status: accepted. Changes the limits of 0001 and 0007; removes the `full` volume of 0012.

## Context
Until now every model had to stay 5 mm inside the print box on every side, and the A1 mini profile also offered a `full` 180 x 180 x 180 mm box.
For the frame and pot generators the owner wants one simple rule for all printed objects, with two orientations: tall and wide.

## Decisions
1. **Two boxes, no third.** The printer's volume is used in two orientations (the X and Z sides swap):
   `wide` 180 x 150 x 100 mm and `tall` 100 x 150 x 180 mm. The `full` box is removed from `config/printers.json`.
2. **The margin is 2.5 mm per side** (`safety_margin_mm`), so the largest model is **175 x 145 x 95 mm in `wide`** and **95 x 145 x 175 mm in `tall`**.
   It is never to be reached: the print box stays 180 x 150 x 100 mm and the models leave 5 mm in total on each axis. `too_big` is still an error
   and `safe_size(name)` is still the one place that knows the numbers, so no code changed except tests and comments.
3. **Applies to every generator, the vase included.** The vase's limits grow slightly (height 175 tall / 95 wide, radius 47.5 tall / 72.5 wide, was
   170 / 90 and 45 / 70); the widest round shape that fits any box is now 145 mm instead of 170 mm because `full` is gone. Nothing that fitted before is refused:
   every preset still passes (the vase version is unchanged, so the preset pictures stay valid).
4. **How the figures were read.** The request was "175 x 95 x 145 for all printed objects, tall and wide, X and Z swapped, the box 180 x 150 x 100 never reached".
   That only works as width 175, height 95, depth 145 in `wide` (and 95 wide, 175 high in `tall`): a 145 mm height would not fit a 100 mm box.
   If other numbers were meant, change the margin or the volumes in `config/printers.json`; the tests that pin the numbers say where.

## Consequences
- A slicer's skirt, brim or prime line must stay inside 2.5 mm of the model's edge or be switched off; the margin is the only room left.
- A saved design that used `build_volume: full` (none of the presets does) is refused with a message that names the volume.
