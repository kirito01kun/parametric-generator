# 0019: Picture frame, first version

Date: 2027-01-01. Status: accepted.

## Context
The frame had a design brief (`generators/frame/README.md` before this version) with five open questions. This records the answers chosen for a first, testable version, and one thing the brief missed.

## Decisions
1. **The photo is held by a pocket with one open edge** (the recommendation): one part, no glue, no clips. The pocket is the photo grown by `clearance_mm`; the window is the photo shrunk by `lip_mm`.
2. **No stand and no hanging holes** in the first version (recommended). A stand would be a second run (`part = frame | stand`), not built.
3. **The overhang warning is accepted**, as the brief recommended, with the presets tested to have *exactly* that one warning (`overhang`) and no other. `check_options` is not used yet: the limit stays the general one until a bridge has been printed.
4. **Two decorations, not more**: the front profile (flat, chamfer, round, cove, with a size) and rounded outer corners, as in the brief's parameter table. Reliefs along the border are left out.
5. **Presets**: the seven print sizes of the brief plus three shaped ones (ten in all); none is test-printed.
6. **`opening_side`** chooses the edge (right, left, front, back); right, the short edge, is the default.
7. **Front shape by stacked slabs** (0.2 mm, the printing layer height), each with the outline moved in; the surface then follows the profile to within one layer and every face of it looks up or outwards.

## What the brief missed
The brief said the only unsupported part is the 3 mm lip. It is not: the front layer also lies over the **channel** through which the photo slides in, and the channel is as wide as the photo, so the front layer above it is a bridge of
**91 mm on a short edge and 131 mm on a long edge** (for a 9 x 13 cm photo; the validator reports about 2800 mm2 of overhang in all). The first version keeps this (the alternative designs are a retainer instead of an open channel, a back that lifts off, or a two-part frame)
and makes the short edge the default, because a bridge of 91 mm is within what the A1 mini prints and a 131 mm one is a worse risk. The README says so, and the advice shows it. **Print one frame before adding anything else**; if it sags, the next step
is a different way of holding the photo, not more parameters.

## Consequences
- The checks, the preview, the views image and the estimate need no change (one closed mesh).
- The estimate is the general one, not fitted to frames.
- Tests use shapely sections instead of `mesh.contains`, which would need the optional `rtree` package.
