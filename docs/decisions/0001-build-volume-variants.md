# 0001: Build volume variants (tall and wide print box)

Date: 2026-12-19. Status: accepted.

## Context
The print box was fixed at 180 x 150 x 100 mm (X, Y, Z), so a vase could be at most 90 mm tall.
Vases want the long side upright (100 x 150 x 180 mm), while flat decorations (ornaments, wall
art) want the old shape. One fixed box cannot serve both.

## Decision
- `core/parametric_generator/build_volume.py` holds the variants: `wide` 180 x 150 x 100 and
  `tall` 100 x 150 x 180. Adding another is one line there.
- A generator that cares adds an optional parameter `build_volume` (a `Literal` of the variant
  names). The generator contract (README section 4) is **unchanged**: it is an ordinary
  enum parameter, so the form shows it as a choice with no UI code.
- The safe size is the print box minus 5 mm per side (`safe_size()`). The generator's own validator
  refuses sizes outside the chosen variant ("Too tall", "Too wide"), and `validate()` receives
  the same safe size as `build_volume=`.
- Parameter fields keep the loosest limits over all variants (the "envelope") as their hard range.
  Fields that depend on the box are marked `json_schema_extra={"limit_axis": "z" | "radius" | ...}`;
  `GET /generators/{id}/schema?build_volume=wide` lowers their `maximum` to the variant, and the
  form reloads the limits when the choice changes.
- Generators without the parameter use `DEFAULT_VOLUME` (`wide`). The vase defaults to `tall`.
- The preview answers with an `X-Print-Box-Mm` header so the viewport draws the right bed.

## Consequences
- Presets may set `build_volume`; tests check each preset against its own variant.
- A new size-limited parameter needs a `limit_axis` so its slider follows the variant.
