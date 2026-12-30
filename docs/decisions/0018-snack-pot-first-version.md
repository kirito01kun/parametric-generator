# 0018: Snack pot, first version

Date: 2026-12-29. Status: accepted.

## Context
0015 decided that a pot and its lid are two closed shells side by side in one mesh, each checked against the print box on its own, and left the build for later.
The first version is built as a separate folder (`generators/snack_pot/`) plus one small change to the shared checks, so it can be merged on its own.

## Decisions
1. **Plug lid, printed upside down.** The lid is a disc with a hollow plug, drawn the way it prints (its top face on the bed). No supports, a smooth top, and the one thing that would need
   them (a knob) is left out of this version. The lip (`lid_overhang_mm`) is how you lift it.
2. **The plug follows the pot's wall.** Both faces of the plug lean inward with height at the pot's taper, so it enters a flared pot without touching it and keeps its wall (a vertical plug in a flared
   pot would jam, a plug leaning only on the outside would be inverted at the tip). The leaning outer face is at most 40 degrees, under the 45 degree overhang limit.
3. **`clearance_mm` is a generator parameter** (default 0.25 per side), not a constant: the right gap depends on the printer. The README says how to find it with the lid printed alone (`print_part`).
4. **`print_part`** (both, pot, lid) gives the pair in one file, or either part for separate runs, with the same geometry.
5. **Outline by a radial factor**, not by offsetting polygons: round, square, hexagon, octagon with a `corner_softness` that blends towards the circle through the corners. One code path (`geometry.revolve`), no
   new dependency, every shape star-shaped so the solids of revolution stay valid. Widths are across the flats so a "64 mm hexagon" is 64 mm.
6. **The shared checks change in one place**: `validate()` splits the mesh into its closed shells and runs the size check on each (0015, item 3). A single-shell mesh gets the same message as before. The
   wall, overhang and bed-contact checks already work on a mesh with several shells and are unchanged. `core/tests/test_size_limit.py` now checks each shell too. The preview, the views image and
   the estimate need no change: they already take the whole mesh (the estimate adds both parts, as the prints share one run).
7. **Not applicable advice is switched off**: `skip_advice = ("vase_mode", "orientation")`: vase mode would ignore the floor and the lid, and turning the pair over makes no sense for two parts.

## Consequences
- The estimate (time, weight, cost) uses the general settings, not fitted to this object: the README says so. Slicing a sample and adding `generator_settings` for `snack_pot` is the next step for accurate numbers.
- The combined size shown in the app can be wider than the print box; each part is within it. The viewport draws the bed outline for the chosen box, so a wide pair visibly extends past it.
- Nothing has been test-printed yet.
