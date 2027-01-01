# Decision log

One short note per choice that a newcomer would ask "why?" about. Add a new one as `NNNN-title.md` (next number: 0017).
Status is at the top of each note. A note is never rewritten after the fact; a later note says it refines or replaces it.

| # | Note | In one line |
|---|---|---|
| 0001 | build-volume-variants | The printer box can be used in different orientations (`wide`, `tall`) |
| 0002 | export-checks-and-views-image | Quick check while editing, full check before export, views image drawn on the server |
| 0003 | vase-modulations | Polygon cross-sections, flutes, ripples, twist |
| 0004 | profile-curve-editor | The draggable profile curve and the `custom` vase profile |
| 0005 | presets-and-gallery | Preset pictures and the freshness test |
| 0006 | roadmap-print-readiness-and-design-workflow | The M11 to M18 plan. **Superseded by 0013**: M11 to M14 were built, M15 to M18 were dropped |
| 0007 | printer-profiles | `config/printers.json` |
| 0008 | print-estimates | Time, filament and cost from a formula |
| 0009 | print-fit-advice | Supports, orientation and vase-mode hints, never errors |
| 0010 | saved-designs | The person's own settings as small JSON files |
| 0011 | part-styles | Styling a custom vase part by part |
| 0012 | a1-mini-profile-and-calibrated-estimates | The Bambu Lab A1 mini profile; estimates fitted to real slices |
| 0013 | docs-per-generator | The roadmap and milestones end; every generator documents itself |
| 0014 | print-envelope-and-margin | Largest model 175 x 145 x 95 mm wide / 95 x 145 x 175 mm tall, 2.5 mm margin; the `full` box is removed |
| 0015 | pot-and-lid-layout | A pot and its lid are two shells side by side in one mesh, each checked against the box on its own |
| 0016 | undo-redo | Undo/redo of the settings is UI state with merged slider drags; no API or contract change |
| 0017 | cookie-cutter-library | A library of fixed shapes as one generator; per-generator checks and estimate settings; packs |
| 0018 | snack-pot-first-version | Pot and plug lid as two shells (lid printed upside down); the size check runs shell by shell |
| 0019 | picture-frame-first-version | Pocket with one open edge, no stand; the open edge is a 91 to 131 mm bridge, accepted for a first test print |

The "M1 to M14" names in older notes and in code comments are the milestones the project was built in. They are history now.
