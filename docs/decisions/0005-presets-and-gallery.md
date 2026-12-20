# 0005: Presets and gallery (M9)

Date: 2026-12-20. Status: accepted.

## Context
`presets.json` and `GET /generators/{id}/presets` existed since M2, but the app showed an empty "Presets" box, and nothing
recorded what a preset looks like. README sections 6.4 and 6.5 ask for a preset pack with gallery renders.

## Decisions
1. **A preset is the values it changes; picking one sets defaults plus those values.** `classic` is `{}`. This keeps `presets.json` short and
   means a preset never keeps a leftover from what you had before. The form shows a preset as active only while it equals it exactly
   (`activePreset`), and says "Custom settings" otherwise.
2. **Picking a preset can change the build volume** (a preset may set `build_volume`); the form then loads that volume's limits like it does
   when you change the choice by hand.
3. **One small picture per preset, committed** in `gallery/<generator id>/<preset>.png` (320 x 400, about 1 MB for all nineteen vase
   presets). They are drawn by the same pure-Pillow renderer as the views image (`render_thumbnail` in `collage.py`, isometric view, no
   text), so no new dependency. The picker shows them through `GET /generators/{id}/presets/{name}/image`, which only answers for names in
   `presets.json`. A missing picture shows a plain card, so a new preset works before its picture exists.
4. **Staleness is a test, not a habit.** `gallery/<id>/manifest.json` stores a digest per preset of (generator id, version, preset values,
   picture size). `core/tests/test_gallery.py` fails when a preset or the generator version changed without redrawing
   (`python cli/main.py gallery <id>` redraws only what is out of date). A geometry change that keeps the version cannot be detected, so bump the
   generator's version when shapes change.
5. `gallery/<id>/README.md` is generated: each preset's picture and the values it sets, ready to read in a repo viewer or reuse for a listing.
   The larger views image (`collage`) stays on demand, because it is big and changes with every tweak.

## Consequences
- A new generator gets the picker for free: add `presets.json`, run the gallery command.
- The preset pack still has to be test-printed before it is sold (README section 6.5); the pictures show the model, not a print.
