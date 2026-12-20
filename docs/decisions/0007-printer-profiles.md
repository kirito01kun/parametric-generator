# 0007: Printer profiles (M11)

Date: 2026-12-20. Status: accepted.

## Context
The print boxes (`wide`, `tall`) and the 5 mm margin were constants in `build_volume.py`, and the vase listed the box names in its own
`Literal`. A different printer meant editing code in two places. M12 (estimates) and M13 (print-fit advice) also need the nozzle, the
layer height and the material, which had no home.

## Decisions
1. **`config/printers.json` holds the profiles**; `core/parametric_generator/printers.py` loads and checks it (pydantic, `extra="forbid"` so a
   misspelled field is an error, not ignored). A profile: `name`, `nozzle_mm`, `layer_height_mm`, `material`, `safety_margin_mm`,
   `default_volume`, `build_volumes` (name -> X, Y, Z in mm). Materials (`density_g_cm3`) are listed once at the top for M12.
2. **One profile is active**: the file's `active`, or `PG_PRINTER`. `PG_PRINTERS_FILE` points to another file. The file is read once per run,
   so edits apply after a restart (the API needs `--reload` or a restart).
3. **The rest of the tool is unchanged in behaviour.** `build_volume.py` builds `BUILD_VOLUMES_MM`, `DEFAULT_VOLUME` and `SAFETY_MARGIN_MM`
   from the active profile, so `safe_size`, `cap_schema`, `validate` and the API work as before. The shipped profile gives exactly the old
   numbers (wide 180 x 150 x 100, tall 100 x 150 x 180, margin 5 mm), and `too_big` is still an error.
4. **The vase's `build_volume` choices come from the profile** (`Literal[tuple(BUILD_VOLUMES_MM)]`); the generator contract is unchanged.
   The choices now appear in the file's order (wide, then tall).
5. **`wide` and `tall` are required names**, because the built-in presets use them. Extra volumes may be added freely (lowercase letters,
   digits, `-`, `_`).
6. **Mistakes stop the start with a message that names the file and the field**, for example
   `printers.generic.nozzle_mm: Input should be greater than or equal to 0.1`. Checks beyond field ranges: a layer cannot be taller than the
   nozzle; the margin must leave room in every box; the material and the active printer must exist.
7. **Read-only API and CLI:** `GET /api/printer`, `GET /api/printers`, `python cli/main.py printers`. No UI is added in this milestone;
   the form already follows the profile through the schema.

## Out of scope
Editing profiles in the UI, and choosing a printer per request (it is a per-run setting). Generator-specific values such as the vase
wall limits stay in the generators; M12/M13 will read nozzle and layer height from the profile.
