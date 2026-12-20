# 0008: Print estimates (M12)

> Updated by 0012: the shipped profile is now the Bambu Lab A1 mini and the formula gained a rounded-line correction, a minimum layer time, a slow first
> layer, a start overhead and an outline term. Numbers below describe the first version; 0012 has the current ones.

Date: 2026-12-20. Status: accepted.

## Context
A person choosing between designs wants to know roughly how long a print takes, how much filament it uses and what that costs. A real
slicer gives the answer but cannot run here (no new heavy dependency, README rule), and its numbers depend on its own settings anyway.

## Decisions
1. **A formula, not a slicer**: `core/parametric_generator/estimate.py` (pure numpy, documented at the top of the file).
   Extrusion width = 1.1 x nozzle. Skin = side area x (wall lines x width) + flat top/bottom area x (top/bottom layers x layer height),
   capped at the model volume (a thin vase wall prints solid). Infill = (volume - skin) x infill share. Weight = printed volume x material
   density; length = printed volume / filament cross-section. Time = printed volume / flow + layers x per-layer overhead, where
   flow = min(max flow, speed x width x layer height).
2. **The numbers come from the printer profile** (0007): nozzle, layer height and material as before, plus a `print_settings` block
   (wall lines, top/bottom layers, infill, average speed, max flow, per-layer overhead, filament diameter) and optional
   `filament_cost_per_kg` with `currency`. All have defaults, so an old file still loads. Cost is shown only when a price is set.
3. **It is an estimate and says so**: the checks panel and the views image label it "(est.)", and the panel names the settings it assumed.
   Not counted: supports, brim, skirt, retractions, acceleration, purge. The checks do not depend on it; it is never an error or a warning.
4. **Where it appears**: `Report.estimate` (also in `POST /generators/{id}/check`), a "Print estimate" block in the checks panel, and rows in the
   measurements table of the views image. It is `null` for a mesh that is not a solid.
5. **Tests**: a 40 mm cube checked against a hand calculation (printed volume 16.56 cm3, 20.5 g, 6.89 m), full and zero infill, the
   thin-wall cap, cost, material and layer-height effects. There is no test against a real slicer; if you slice a few prints, compare the
   numbers and adjust `print_settings` (especially `print_speed_mm_s` and `layer_overhead_s`) until they agree for your printer.

## Out of scope
Support estimates and orientation (M13), per-generator settings, and a UI to edit the print settings.
