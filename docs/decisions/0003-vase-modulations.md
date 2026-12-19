# 0003: Vase modulations (M8)

Date: 2026-12-19. Status: accepted.

## Context
README section 6.2 planned `sides` (0 = round, 3 to 12), fluting and waves for the vase, one pull request each.

## Decisions
1. **`cross_section` is a dropdown ("round", "3 sides" ... "12 sides"), not an integer `sides`.** The form is built from the
   schema (M5) and a number slider would offer 1 and 2 sides, which make no polygon. Strings from a fixed list cannot be wrong.
2. **The profile radius is the polygon's corner radius.** A polygon then never exceeds the round vase with the same radii, so the
   print-box width check stays simple and safe (the check counts the corner radius).
3. **The inside wall offset is computed from the numeric slope of the whole outer surface** instead of a formula per effect, so
   every effect (ribs, flutes, ripples, polygon sides, twist) keeps `wall_mm` square to the wall without extra code. At a sharp
   polygon corner the steeper of the two one-sided slopes is used. Old presets changed by less than 0.04% in volume.
4. **Resolution floors inside `build()`**: 8 points per flute, a point on every polygon corner, 12 rows per ripple. Aliased
   effects produced thin-wall errors and facets in the preview; raising the resolution only where needed costs little.
5. **Flutes cut inwards only**, with flat lands between grooves (a different look from the smooth sine ribs, which stand out and in).

## Consequences
Version 0.3.0 changes geometry slightly for existing settings that use ribs or twist (numeric instead of analytic slope), so the
nine v0.2 presets are guarded by golden volumes in `generators/vase/tests/test_vase_modulations.py`. No change to the generator
contract.
