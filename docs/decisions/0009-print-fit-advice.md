# 0009: Print-fit advice (M13)

Date: 2026-12-20. Status: accepted.

## Context
The checks say whether a model is printable. They do not say how to print it well: whether it will need supports, whether turning it would
avoid them, or whether it could be printed as a one-wall spiral ("vase mode"). Slicers answer this only after you slice.

## Decisions
1. **Advice is a separate list, never an error or warning.** `Report.advice` (also in `POST /generators/{id}/check`) holds items
   `{code, title, message, data}`. It does not change `ok`, `summary` or the export gate. `check(..., with_advice=False)` skips it.
2. **Three hints, in `core/parametric_generator/advice.py`** (numpy and trimesh only, no new dependency):
   - `supports`: faces leaning out more than 45 degrees from vertical (the existing overhang limit) get a ray straight down; the distance
     to the model or bed below is the height of support. Volume = sum of face area seen from above x that height. Weight assumes support
     is 15 % dense plastic. Says "No supports needed" when the overhang area is under 10 mm2.
   - `orientation`: only when supports are needed (and at least 1 g). The model is *turned in a copy* (the six axis directions and the
     largest flat faces) and a turn is suggested only if it still fits a print box variant, rests on at least 25 mm2 of bed and
     saves at least 1 g and 40 % of the support. The model is never changed; the person turns it in the slicer.
   - `vase_mode`: only for open containers (the top slice shows an outer outline and a hole). The model is sliced at 70 heights. It
     qualifies when the outer outline is one loop at every height and each slice sticks out past the one below by less than 45 degrees.
     The message gives the single wall thickness (1.1 x nozzle) and the usual slicer settings, and tells the person to check the slicer preview.
3. **Estimates from the mesh alone.** A slicer's tree supports use less and its angle is a setting; the message says "roughly".
   The vase mode verdict is conservative: an inner post counts as "more than one part" although some slicers would ignore it.
4. **Speed**: about 0.2 s for typical vase presets and under 1 s for a vase with a large overhang (the downward ray cast first narrows
   triangles by a box test from above). It runs in the quick check.
5. **Tests** use solids of revolution with known answers: a mushroom (cap underside area x 20 mm of support, hand-calculated), a shelf that
   stops the support early, a sphere (no turn helps), a cup, a fast-flaring cup (about 51 degrees), a cup with a post, and every vase preset.

## Out of scope
Choosing the orientation in the 3D preview or exporting the turned model, tree or bridge-aware support estimates, and advice per generator
(for example wall thickness for vase mode in the vase's own parameters).
