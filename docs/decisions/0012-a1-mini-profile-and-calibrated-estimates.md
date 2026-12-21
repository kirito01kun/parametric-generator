# 0012: The Bambu Lab A1 mini profile and calibrated print estimates

Date: 2026-12-20. Status: accepted. Refines 0007 (profiles) and 0008 (estimates). The `full` volume described below was removed by 0014.

## Context
The estimates of 0008 used a generic printer (45 mm/s, 11 mm3/s). The only printer in use is a **Bambu Lab A1 mini**, which prints several times
faster and slows down in ways a single average speed cannot describe. Comparing the old estimate with a real slicer on the 19 vase presets
showed it was **3x too slow for smooth vases and 25 % too fast for fluted ones**, and **11 % too heavy** on every preset.

## Evidence
* Specifications (Bambu Lab): build volume 180 x 180 x 180 mm, 0.4 mm nozzle supplied, toolhead up to 500 mm/s and 10,000 mm/s2, hot end up to
  28 mm3/s (measured with ABS at 280 degrees), 300 degrees maximum.
* Slicer defaults, read from Bambu Studio's own profile files ("Bambu Lab A1 mini 0.4 nozzle", "0.20mm Standard @BBL A1M", "Bambu PLA Basic @BBL A1M"):
  0.2 mm layers, 2 wall loops, 5 top / 3 bottom layers, 15 % infill, outer wall 200 mm/s, inner wall 300, sparse infill 270, acceleration 6000 mm/s2,
  PLA Basic **21 mm3/s** and **1.26 g/cm3**, slow-down for cooling when a layer takes under **6 s**.
* **26 real slices**: the 19 vase presets plus 7 solid shapes (cubes, a plate, a block, two cylinders), sliced with OrcaSlicer 2.5.4 (a Bambu Studio
  fork that ships the same A1 mini profiles) from the exported STL files. Print time, weight and plastic volume per print, and per layer, were
  read from its statistics file. They are kept in `core/tests/data/a1mini_slicer_reference.json`.

## What the slices showed
* **Walls are about 75 % of a vase's time.** Infill barely matters for a thin wall; the speed of the walls does.
* A **layer never takes less than ~6 s** (cooling slow-down). A smooth 80 mm vase is 400 layers of about 8 s, however fast the printer is.
* **Ribs, flutes and twists are slow**: the toolhead cannot reach full speed on small turns. Time per layer grew almost linearly with how many
  full turns the outline makes (1.9 for a smooth vase, 19 for the fluted column, which takes 4 hours against 54 minutes).
* The first layer is slow (~6.6 mm3/s) and each print has a fixed start (~4 min with preparation and priming).
* Plastic used is ~10 % less than width x height x length, because an extruded line is a rounded strip: area = h x (w - h x (1 - pi/4)).
  Infill is already defined as a share of the volume, so it is not reduced.

## Decisions
1. **A `bambu-a1-mini` profile is the active printer.** Nozzle 0.4, layer 0.2, material `Bambu PLA Basic` (1.26 g/cm3), the settings above.
   `wide` (180 x 150 x 100) and `tall` (100 x 150 x 180) are unchanged, because the presets and their tests are written against them; a new
   **`full` volume, 180 x 180 x 180 mm, is the printer's real build volume**, so up to 170 x 170 x 170 mm models are now allowed (a vase can be
   170 mm across and 170 mm tall). The vase offers it automatically. The generic profile stays in the file; `PG_PRINTER=generic-180x150x100` selects it.
2. **Four optional print settings** (`printers.PrintSettings`; at their defaults they change nothing, so older files give the same numbers):
   `min_layer_time_s`, `first_layer_flow_mm3_s`, `start_overhead_s`, `turn_penalty_s`.
3. **The estimate**, layer by layer (`estimate.py`): `layer = max(min_layer_time, volume per layer / flow + overhead + turn_penalty x turns)`,
   `time = start_overhead + first layer volume / first_layer_flow + layers x layer`. *Turns* is how winding the outline is (`outline.py`): the
   number of full turns of its contours, from ten cuts through the mesh (about 0.03 s). Skin plastic is multiplied by the rounded-line factor.
4. **Fitted values** (least squares on the 26 slices, parameters bounded to physical ranges): effective flow **19.4 mm3/s** (below PLA Basic's 21),
   **1.5 s** per layer overhead, **1.2 s** per full turn per layer, **255 s** start. The A1 mini row of `config/printers.json` holds them.
5. **A regression test keeps it honest**: `core/tests/test_estimate.py` rebuilds all 26 shapes and requires median time error under 10 % and the worst
   under 22 %, weight median under 5 % and worst under 15 %.

## How accurate is it?
Against the same slicer on the 26 shapes it was fitted to: **time median 6 %, 20 of 26 within 10 %, 23 within 15 %, worst 17 %** (three ribbed or
wavy vases, one smooth vase at +12 %, one tiny cube at +12 %, one cylinder at -10 %). **Weight median 2.5 %, 18 of 26 within 5 %, worst 11 %** (a small thin vase;
solid shapes come out about 5 % light). In a leave-one-out check the typical error stayed under 9 %, with a worst case of about 30 % for a tiny
20 mm cube, where the 6 s layer minimum dominates. So: good for comparing designs and planning a day; **do not promise a customer a time from it**.

Limits: it was fitted on thin-walled vases and simple solids, not on every shape; it assumes one object, no supports, no brim, 0.20 mm Standard,
Bambu PLA Basic and a 0.4 mm nozzle. A different layer height, nozzle, material, speed profile or Bambu Studio version needs new reference slices.
Real Bambu Studio will differ from OrcaSlicer by a few percent.

## Calibrating further
Slice a design in Bambu Studio and compare its time and weight with the checks panel. If a kind of shape is consistently off, add its numbers to the
reference file (STL settings, `time_s`, `weight_g`) and adjust `turn_penalty_s`, `layer_overhead_s` and `max_flow_mm3_s` until the regression test and
your own prints agree. The method is in this record: fit `start_overhead_s`, `max_flow_mm3_s`, `layer_overhead_s` and `turn_penalty_s` to the reference
times (scipy `least_squares`, bounds as above), keeping `min_layer_time_s` (6) and `first_layer_flow_mm3_s` (6.6) from the slicer's own profile and layer data.

## Out of scope
Per-feature speeds (outer wall, inner wall, infill separately), acceleration modelling, supports and brim (M13), and a UI to edit print settings.
