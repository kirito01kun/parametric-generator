# 0006: Roadmap: print readiness and design workflow (M11 to M16)

Date: 2026-12-20. Status: superseded by 0013. M11 to M14 were built; M15 to M18 were dropped.

## Context
M0 to M10 give one good generator with checks, presets, a gallery and a curve editor. Before adding a second generator, the tool itself
should tell you more about a print and make designs easier to keep and compare. The printer's box may change (see 0001), so printer
facts should stop being constants in code.

## Decisions
1. **Two groups, inserted before the second generator.** Print readiness (M11 to M13) and design workflow (M14 to M16). The second generator
   moves to M17 and the selling toolkit to M18, so both use the new features from day one.
2. **M11 comes first** because M12 and M13 need a printer (nozzle, layer height, material) and M14 and M16 store it with a design.
   `BUILD_VOLUMES_MM` becomes the default content of a printer-profile file; the safe size rule (box minus 5 mm per side) is unchanged and
   `too_big` stays an error.
3. **Estimates and advice are never errors.** M12 and M13 add measurements and hints only; the only blocking checks stay those in README section 5.
   Estimates are labelled as estimates (no promise of the slicer's number).
4. **Order inside each group is flexible:** M12 and M13 are independent of each other; M15 needs M14 (compare uses saved designs);
   M16 needs M14.
5. **No new heavy dependencies planned.** Time and filament come from the mesh volume and surface plus printer settings; undo/redo is UI state.
   A real slicer run is out of scope; if wanted later it needs its own issue.

## Acceptance outline
- M11: a printer profile file with at least `wide` and `tall`; adding a profile needs no code change; tests for unknown names and for limits.
- M12: estimate for a sample of presets, with a stated tolerance in a test against a hand-calculated case.
- M13: orientation advice never changes the model; vase-mode hint names the setting that blocks it.
- M14 to M16: round-trip tests (save, load, equal settings), version-mismatch message, undo/redo tests in vitest.
