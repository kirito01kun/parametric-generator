# 0002: Export, the checks panel and the views image

Date: 2026-12-19. Status: accepted.

## Context
M7 adds three things people use together: a Checks section that shows errors, warnings and measurements, an Export STL
button, and an image of the model from every direction with its measurements (for checking a design at a glance and,
later, for listings). The full wall-thickness check takes about 2.7 s on a default vase, which is too slow to rerun on every
slider move.

## Decision
- **Two levels of check.** `POST .../check` measures the **preview-resolution** mesh with 300 wall samples (about 1 s) and drives
  the live Checks section (debounced 0.7 s). `POST .../export/stl` builds at **full resolution**, runs the **full check**
  (`wall_samples` default) and answers `422 "Export blocked: ..."` if there is an error. The export is the gate; the panel is a
  guide, and says so ("Quick check. The full check runs again when you export.").
- **One report object.** `report.check(mesh, params)` returns `Report(issues, measurements)`; the CLI, the API and the
  collage all use it. It measures wall thickness once and hands it to `validate(..., thickness=...)` (an optional argument added
  for this) so the rays are cast only once.
- **Warnings never block, errors always do.** The UI also disables the button while the quick report has errors.
- **The views image is drawn on the server with Pillow and numpy** (flat-shaded faces, back to front), not in the browser and not
  with matplotlib. That makes it testable here, usable from the CLI and a later batch tool (M18), and keeps the dependencies
  small. It is built from a mesh capped at `COLLAGE_CAPS` (128 x 96) and takes about 1-2 s. All text is ASCII so any font works.
- **The image is allowed even when checks fail**: it shows the result in its header and the issues in its table.
- **File names come from the settings**: `<generator>-<8 hex of sha1 of the settings>.stl` / `...-views.png`.
  The same settings give the same name; a different setting gives a new one.

## Consequences
- A model can pass the quick check and still be refused at export (rarely: a thin spot only visible at full resolution). The UI shows the
  API's message in that case.
- The collage is a drawing of the mesh, not a render: overlapping concave parts are ordered by face centre, which is
  fine for vases and similar decorations. If a future generator shows ordering artefacts, switch to a depth buffer in
  `_draw_model` only.
- A generator needs nothing new: the report, export and image work from `Params` and `build()` alone.
- 3MF export and a `/validate` upload endpoint remain planned.
