# 0011: Part-by-part styling of the custom vase

Date: 2026-12-20. Status: accepted.

## Context
With the custom profile (0004) you draw the silhouette, but ribs, flutes, ripples, twist and the cross-section were one setting for the
whole vase. The wish: style the whole vase, or split it into parts between the points and tweak each part separately.

## Decisions
1. **`style_mode`** (`whole` | `parts`) for the custom profile. `whole` is exactly the old behaviour; the code path for one part does no
   blending, so existing vases are bit-for-bit unchanged (their golden tests still pass).
2. **`parts`: one `PartStyle` per stretch between two points** (points - 1 of them). `PartStyle` has the ten surface settings with the
   same limits as the whole-vase ones; a test keeps the two lists in step. Wall, floor, resolution and the profile stay global.
3. **Cross-fade, not stitching.** Each part's look is computed over the whole height (`R_k`) and the parts are blended with smoothstep weights
   that change over `part_blend_mm` (2 to 40 mm) around each boundary: `R = sum_k w_k R_k`. The surface has no step even between
   different rib counts or cross-sections, the mesh topology does not change, and a part blend that is longer than half of a neighbouring
   part is shortened so the weights stay between 0 and 1.
4. **Twist adds up from part to part, ripples count within their part.** Ribs of the same count therefore continue across a
   boundary when only the twist changes.
5. **Checks stay honest**: the "too wide" bound blends each part's profile + ripples + half rib depth with the same weights, and "too narrow"
   samples the real blended surface. The mesh resolution covers every part (flutes, polygon corners of all parts, ripples per part).
6. **The list follows the curve.** Adding a point splits a part (both halves keep its settings), removing a point merges two (the lower one's
   settings stay) (`syncParts`, done in the same state update as the curve change). A preset that changes the point count gets its
   list padded or cut (`normalizeLinkedParts`); the API refuses a list of the wrong length with a clear message.
7. **UI**: a new generic field kind (`widget: "part_styles"`, items by `$ref`, `curve_key` names its curve). Numbered tabs choose the part
   (the curve editor shows the same numbers as clickable bands), and the part's settings are drawn with the form's own field
   components. `show_when` can now be a list of conditions (any may hold) so the whole-vase settings show for built-in profiles and for
   a custom vase in `whole` mode.

## Consequences
- Saved designs (0010), presets and the checks take the `parts` list as it is. Applying a design or preset goes through `presetValues`, which pads
  or cuts the parts to match the points, so a design saved before parts existed still opens. Changing the curve and its parts is one
  state update (`valuesAfterChange`), which the planned undo/compare (M15) can treat as a single step.
- Another generator with a curve can offer part styles with no UI code.
- Vase version 0.5.0: the gallery pictures were redrawn, and `banded-urn` is a preset that uses parts.
- Mixed polygon cross-sections get a mesh point on every corner only while their lowest common multiple is at most 240; beyond that the
  largest polygon wins and the others may look slightly shaved.
