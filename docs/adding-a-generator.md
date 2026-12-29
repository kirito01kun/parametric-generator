# Adding a generator

Each generator is one folder, `generators/<id>/`. The API, web app, CLI and tests find it by itself, so a new generator needs no UI code.
The vase (`generators/vase/`) is the reference: copy its pattern.

## 1. Decide before coding
Write down, in the generator's README (use `docs/generator-readme-template.md`):
- **What it makes** and who prints it (one paragraph).
- **The size rule.** Everything must fit the print box with a 2.5 mm margin per side (`AGENTS.md` rule 0): at most 175 × 145 × 95 mm `wide`
  or 95 × 145 × 175 mm `tall`. Check which box fits the typical object (a picture frame lies flat in `wide`: a 10 × 15 cm photo needs about
  116 × 166 mm; a pot may be `tall`). Add a `build_volume` parameter if more than one box makes sense.
- **How many parts.** The contract returns one mesh. A part that comes with a lid or a stand is either printed in separate runs (one generator
  parameter such as `part = body | lid`) or laid out side by side as two closed shells in one mesh. Pick one and record it in a decision note before building.
- **Parameters** with units, ranges that cannot exceed the safe size, and a default for every one.

## 2. The folder
```
generators/<id>/
├─ __init__.py
├─ generator.py     # exposes GENERATOR, a Generator subclass with a Pydantic Params model, build(), id, name, version
├─ presets.json     # name -> only the values that preset changes (6 to 10 good ones)
├─ README.md        # the generator's own documentation
└─ tests/
```
Rules the code must follow are in `docs/architecture.md` section 3 (millimetres, Z-up, bottom on Z = 0, one watertight mesh, deterministic,
no I/O). The settings form is built from the JSON Schema (`AGENTS.md`, "UI conventions"): every property needs a `default` and a `description`; use
`json_schema_extra` for `limit_axis`, `show_when` and widgets.

## 3. Tests every generator needs
- The defaults and every preset build, pass `validate()` with no errors, and fit their box (`core/tests/test_size_limit.py` checks all generators).
- The schema renders in the form (`api/tests/test_schema_form.py` checks all generators).
- Each parameter at its minimum and maximum builds a valid mesh or is refused with a clear message (never a corrupt mesh).
- Same parameters, same mesh (determinism).
- Anything geometric you can calculate by hand (a volume, a width) is checked against the hand calculation.

## 4. Pictures and docs
- `python cli/main.py gallery <id>` draws one picture per preset into `gallery/<id>/`. `core/tests/test_gallery.py` fails while one is missing or out of date.
  Bump the generator's `version` whenever the geometry changes, then redraw.
- Write the generator's README from the template. Keep it true: it lists the real parameters, the real presets and what has been test-printed.
- Note any decision that the next person would ask "why?" about in `docs/decisions/NNNN-title.md`.
- Add a line to the generator table in the project `README.md`.

## 5. Libraries of fixed designs
If the product is a collection rather than a formula (cookie cutters), keep the designs as data and let one generator turn any of them into a model (`generators/cookie_cutter/`):
a `library` object on the generator (`entries()` gives dicts with `id`, `name`, `category`, `tags`; `image_path(id)` gives an SVG), and a string parameter marked
`json_schema_extra={"widget": "library"}`. The web app then shows a picture browser with search and categories instead of a drop-down, and `python cli/main.py pack <id>`
can make whole packs. Keep provenance (source, author, licence) for every design, and test that the data files agree one to one.

## 6. When the general checks or estimate do not fit the object
Do not weaken the general rules. Say what is different, in the open:
- `check_options(params)` on the generator: settings for `validate()` (`min_wall_mm`, `overhang_limit_deg`, `overhang_min_area_mm2`, `min_bed_contact_mm2`). The report carries them
  and the checks panel names them. Use it when the object makes a default check misleading (a cookie cutter's cutting edge is thinner than the default wall limit on purpose).
- `skip_advice`: codes of print-fit advice that do not apply (`vase_mode` for anything that is not a vase).
- `generator_settings` in `config/printers.json` (per printer, per generator id): print settings fitted to how that printer prints that kind of object. The general estimate was fitted to
  vases and solid blocks; a thin ring printed far differently (26 % median error before, 2 % after). **Slice a sample with the real slicer before trusting an estimate for a new kind of
  object**, keep the numbers in a reference file next to the generator's tests, and test the estimate against them.

## 7. Done means
All tests pass (`make test`, `make web-test`), the app shows the generator with a live preview and a green checks panel for every preset,
the gallery pictures are current, the README is written, and at least the default preset has been test-printed (say so in the README, or say it has not).
