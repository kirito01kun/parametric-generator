# 0004: Profile curve editor (M10)

Date: 2026-12-19. Status: accepted.

## Context
README section 6.2 planned `profile_points` (4 to 8 control points, smooth spline) and a draggable editor. The settings form is built
only from the JSON Schema and knew numbers, choices and switches, so a list of points did not fit.

## Decisions
1. **`custom` is one more `profile`, and `profile_points` is a normal Pydantic field**: `list[tuple[height, radius]]` with 4 to 8
   points. The generator contract is unchanged. The other profiles keep working exactly as before (version 0.4.0; the golden volume
   tests pass).
2. **A point is `[height as a fraction 0..1, radius in mm]`.** A fraction keeps the shape when `height_mm` changes. The first point is
   at 0 and the last at 1 (so the vase always has a base and a top), neighbours are at least 0.03 apart (the editor and the API both
   enforce it), the radius is 10 mm up to the build volume's limit.
3. **Monotone cubic (Fritsch-Carlson) instead of a free spline.** It goes through every point and never overshoots between two points,
   so a point cannot push the vase past the size limit or pinch the wall by surprise. It is implemented in numpy
   (`core/parametric_generator/curves.py`, no new dependency) and ported line for line to `web/src/curve.ts`; both test suites check the
   same golden values so the editor draws what the generator builds.
4. **The form gets one new field kind, `profile_curve`** (JSON Schema: `type: array`, `widget: "profile_curve"`, `items.prefixItems` with
   the two ranges, `minItems`/`maxItems`). It is generic: another generator with a profile curve gets the editor for free.
5. **`show_when`**: any field can say `{"profile": ["custom"]}` and the form shows it only while `profile` has one of those values. The
   curve is shown only for `custom`; base radius, neck radius and bulge are hidden for `custom` because they are ignored there.
   Hidden fields keep their value and are still sent.
6. **The radius limit follows the build volume** like the other size fields: `limit_axis: "radius"` on an array lowers the last number of
   every point (`cap_schema`), and the form clamps the points when the volume changes.
7. **Accessible editing**: dots are focusable sliders (arrow keys, Shift for big steps, Delete to remove an inner point) and a table
   below sets exact values.

## Consequences
- A new generator with a curve needs no UI code. `api/tests/test_schema_form.py` checks that a curve field has its ranges and a default.
- The curve is drawn stretched to fill the plot (not to scale): a tall vase looks wider in the editor than it is. Heights are labelled
  in mm.
