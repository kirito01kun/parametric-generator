# 0015: A pot and its lid are laid out side by side

Date: 2026-12-21. Status: accepted, not built yet (it is built with the snack-pot generator).

## Context
The generator contract returns one mesh. A snack pot has two parts, the pot and the lid, and they are printed in one run on the same bed.

## Decisions
1. **One mesh with two closed shells**, the pot and the lid, standing side by side on Z = 0 with a gap between them. Each shell is watertight on its own.
2. **Each part must fit the print box on its own** (175 x 145 x 95 mm wide or 95 x 145 x 175 mm tall, 0014). The two together may be wider than the box:
   the slicer is told to place them, so the owner moves the lid when slicing. The size check therefore looks at each shell, not at the combined size.
3. **What this needs in the core when the generator is built:** `validate()` splits the mesh into its shells and applies the size check (and the wall, overhang and
   bed-contact checks) to each; the preview and the views image show both; the print estimate adds both. This is a change to the checks, not to the contract
   (a generator still returns one `trimesh.Trimesh`), and it gets its own tests.
4. **The generator's README** says where the lid sits and how much clearance it has (a printer setting, not a constant).
