# 0010: Saved designs (M14)

Date: 2026-12-20. Status: accepted.

## Context
Presets are the maker's ready-made starting points (`generators/<id>/presets.json`, with pictures). People also want to keep *their own*
settings, find them next time, and change or remove them, without editing a repository file by hand.

## Decisions
1. **One small JSON file per design**: `designs/<generator id>/<design id>.json` with `name`, `generator`, `generator_version`, `saved` and
   `values`. The folder is `designs/` in the repository or the one named by `PG_DESIGNS_DIR`. It is created on the first save.
   The files are plain text, so they can be copied, shared in a zip (`share_sync` includes them) and read by a person.
2. **A design stores every setting**, not only what differs from the defaults like a preset, so a later change of a default does not change it.
   Applying one is "defaults + its values", exactly like a preset (`presetValues`), so build-volume limits and clamping work the same.
3. **Settings are checked with the generator before saving** (its own `Params` model, which includes the size limits). A design that
   cannot be built is refused with the generator's message, so every stored design loads. Settings the generator does not have are dropped.
4. **The id comes from the name when first saved** (`Tall blue vase` -> `tall-blue-vase`; a taken id gets `-2`, `-3`, so nothing is
   overwritten). Renaming changes only the name. Ids match `[a-z0-9-]{1,64}` and are the only way a request reaches a file, so a
   request cannot reach outside `designs/<generator>/`. Names: 1 to 60 characters, spaces collapsed, no control characters. At most 500 per generator.
5. **API**: `GET/POST /generators/{id}/designs`, `PUT/DELETE /generators/{id}/designs/{design_id}`. `PUT` renames (`name`), replaces the
   settings (`values`), or both. Unknown generator or design: 404. Bad name or settings: 422 with a sentence for the person.
6. **Version note**: `generator_version` is stored, and the list marks a design `outdated` when the generator has changed since. The panel says so;
   the design still applies, and if the new version refuses the old values the preview shows the usual message. Replacing the settings ("Update")
   records the current version. Migrating old designs automatically is out of scope (the file format and import message are M16).
7. **UI**: a "My designs" section above the presets in the parameters panel: save the current settings under a name; click a design to apply it
   (the active one is highlighted and named below the list); Update (replace its settings with the current ones), Rename and Delete (asks
   "Delete? Yes / No"). No pictures yet. A damaged file in the folder is skipped, never fatal.

## Consequences
- `designs/` holds personal data: keep it in your repository if you want the designs versioned, or add it to `.gitignore` if not.
- Designs are saved on the machine that runs the API. Moving to another machine means copying the folder.
