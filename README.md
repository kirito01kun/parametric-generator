# Parametric Generator

A toolkit that turns a handful of parameters into print-ready, watertight STL files
(vases first, then ornaments, lamp shades, wall art, etc.), with a web UI for live
preview and export. Built so humans and AI agents can add new generators in parallel
without stepping on each other.

---

## 1. Goals and non-goals

**Goals**
- Generate **valid, printable STL** from parameters (FDM).
- Make every generator a small, self-contained **plugin** with a strict contract.
- Provide a **web UI** that is auto-built from each generator's parameter schema, so
  adding a generator never requires writing UI code.
- Make quality **automatic**: validation, tests and CI guard every contribution.
- Keep the workflow friendly to **AI agents** (clear conventions, small tasks, tests as the judge).

**Non-goals (for now)**
- A general-purpose CAD program (sketcher, constraint solver, assemblies).
- Freeform sculpting or mesh editing.
- User accounts, payments, or a marketplace (selling happens on external platforms).

---

## 2. Tech stack

| Layer | Choice | Why |
|---|---|---|
| Language (core) | **Python 3.11+** | Best CAD/mesh ecosystem, easy for AI agents |
| Fast parametric surfaces | **numpy + trimesh** (+ `manifold3d` for booleans) | Fast enough for live preview, watertight by construction |
| Solid modelling (when needed) | **build123d** (OpenCascade) | Text, fillets, STEP export, complex booleans |
| API | **FastAPI** + Pydantic | Schemas for free, auto docs, easy testing |
| Frontend | **React + Vite + TypeScript + three.js (react-three-fiber)** | Standard, great 3D viewer support |
| Tests | **pytest**, **vitest** | |
| Lint/format | **ruff**, **mypy** (py); **eslint**, **prettier** (ts) | Consistency across contributors |
| CI | **GitHub Actions** | Runs tests + exports every generator |
| Packaging | **uv** or **poetry**; `pnpm` for web | Reproducible environments |

**Key design decision — hybrid geometry.** Vases are surfaces of revolution with
modulation (twist, ribs, waves). Building these as a parametric mesh
`r(z, θ)` with numpy is fast (live preview in milliseconds) and closed/watertight by
construction. OpenCascade booleans are slower and can fail on wavy surfaces. So:
use **mesh-based generation for the body**, and **build123d only for features that
need it** (engraved text, fillets, hanging loops, STEP export).

---

## 3. Repository layout

```
parametric-generator/
├─ README.md
├─ AGENTS.md                  # Rules for AI agents and new contributors
├─ LICENSE
├─ requirements.txt           # Python dependencies
├─ pytest.ini
├─ .github/workflows/ci.yml
├─ core/                      # Shared library (no UI, no web)
│  ├─ parametric_generator/
│  │  ├─ contract.py          # Generator base class, ParamSpec, Result
│  │  ├─ registry.py          # Auto-discovers generators
│  │  ├─ geometry/            # Revolve, loft, pattern, text helpers
│  │  ├─ validate.py          # Printability checks
│  │  ├─ export.py            # STL/3MF (and STEP where available)
│  │  └─ units.py             # Everything in millimetres
│  └─ tests/
├─ generators/                # One folder per generator (the plugin area)
│  ├─ vase/
│  │  ├─ generator.py
│  │  ├─ presets.json         # Named parameter sets
│  │  ├─ README.md            # Params, screenshots, print tips
│  │  └─ tests/
│  └─ _template/              # Copy this to start a new generator
├─ api/                       # FastAPI app
│  ├─ main.py
│  └─ routes/
├─ web/                       # React UI
│  ├─ src/
│  └─ package.json
├─ tools/                     # Helper scripts (share_sync.py: zip pack/apply/undo)
├─ cli/                       # `parametric-generator export vase --preset tall --out out/`
├─ docs/
│  ├─ architecture.md
│  ├─ adding-a-generator.md
│  └─ printing-guidelines.md
└─ gallery/                   # One small picture per preset (gallery/<generator>/), made by `cli/main.py gallery`
```

---

## 4. The generator contract

Every generator is a class implementing the same interface. This is the single most
important rule in the project: **the UI, API, CLI and tests all work on this contract,
so a new generator is just one folder.**

```python
# core/parametric_generator/contract.py  (sketch)
from pydantic import BaseModel, Field
import trimesh

class Generator:
    id: str            # "vase"
    name: str          # "Vase Maker"
    version: str       # semver, bump on geometry changes
    Params: type[BaseModel]   # Pydantic model = the parameter schema

    def build(self, params: BaseModel) -> trimesh.Trimesh:
        """Return a single watertight mesh in millimetres, Z-up, sitting on Z=0."""
        raise NotImplementedError
```

Parameter schemas use Pydantic fields with **min/max, defaults, units and
descriptions**; the API exposes them as JSON Schema and the UI renders sliders and
inputs automatically:

```python
class VaseParams(BaseModel):
    height_mm: float = Field(80, ge=40, le=90, description="Overall height")
    base_radius_mm: float = Field(35, ge=15, le=120)
    wall_mm: float = Field(1.6, ge=0.8, le=6)
    ...
```

**Build volume variants.** The printer's box can be used in different orientations (`wide` 180 × 150 × 100 mm, `tall` 100 × 150 × 180 mm; `core/parametric_generator/build_volume.py`). A generator that cares adds an ordinary enum parameter `build_volume`; its size limits are then checked against that variant, and the form's slider maximums follow the choice. The vase defaults to `tall`; generators without the parameter use `wide`. See `docs/decisions/0001-build-volume-variants.md`.

**Rules every generator must follow**
1. Output is **one watertight, manifold mesh**, units in **mm**, **Z-up**, bottom at **Z = 0**, flat base.
2. Parameters are validated by the schema; invalid combos raise a clear error (never a corrupt mesh).
3. Deterministic: same params → same mesh (seed any randomness as a parameter).
4. No I/O, no globals, no UI code inside a generator.
5. Must ship with a preset file, a README, and tests.

---

## 5. Validation (printability gate)

`core/parametric_generator/validate.py` runs on every generated mesh and returns a report that the
UI shows and CI enforces:

| Check | Rule (FDM defaults, configurable) |
|---|---|
| Watertight / manifold | Must pass |
| No degenerate/duplicate faces | Must pass |
| Positive volume, correct normals | Must pass |
| Flat bottom on Z=0 | Contact area ≥ threshold |
| Minimum wall thickness | ≥ 2 × nozzle width (default 0.8 mm) |
| Overhang angle | Warn above 45° (allow per-generator override, e.g. vase-mode shapes) |
| Size limit | Whole model inside the print box with 5 mm to spare on every side. The box depends on the build volume variant: `wide` 180 × 150 × 100 mm (at most 170 × 140 × 90) or `tall` 100 × 150 × 180 mm (at most 90 × 140 × 170). Error, not a warning |
| Triangle budget | Warn above ~1.5M triangles (huge files hurt slicers and buyers) |

Severity levels: **error** (blocks export), **warning** (shown to user).

How the checks are implemented (`core/parametric_generator/validate.py`):

| Issue code | Severity | Rule |
|---|---|---|
| `not_watertight`, `bad_winding`, `bad_volume` | error | Closed, consistently oriented mesh with positive volume |
| `degenerate_faces`, `duplicate_faces` | error | No zero-area or repeated triangles |
| `not_on_bed` | error | Lowest point at Z = 0 (±0.01 mm) |
| `small_bed_contact` | warning | Under 25 mm2 of flat surface on Z = 0 |
| `thin_wall` | warning below 0.8 mm, error below 0.4 mm | Wall thickness measured by shooting about 600 rays inward from sampled faces (fixed seed, repeatable). Takes about 2 s for 30k triangles; large meshes get fewer samples |
| `overhang` | warning | 10 mm2 or more of surface leaning past 45° from vertical (faces on the bed excluded) |
| `too_big` | error | Larger than the safe size of the chosen variant (`safe_size(name)`; 170 × 140 × 90 mm for the default `wide`, `SAFE_MAX_SIZE_MM`) |
| `too_many_triangles` | warning | Triangle budget |

The wall and overhang limits are keyword arguments of `validate()` (`min_wall_mm`,
`overhang_limit_deg`, ...), so a caller can loosen or skip them (for example
`overhang_limit_deg=None` for vase-mode shapes) without changing the generator contract.
If the geometry is already broken (open, inside-out, degenerate), the wall and overhang checks are skipped.

---

## 6. The Vase Maker (first generator)

### 6.1 Concept
A vase is a surface of revolution, **profile curve × modulation**, with a hollow
interior, a thick floor and a flat base.

Outer surface: `R(z, θ) = profile(z) × modulation(z, θ)`
Inner surface: outer offset inward by `wall_mm` (with a solid floor of `floor_mm`).

### 6.2 Parameters (v1)

**Shape**
- `height_mm`, `base_radius_mm`, `neck_radius_mm`, `lip_radius_mm`
- `profile` (named shapes: bulb, cylinder, amphora, bottle, tapered, hourglass) or `custom`
- `profile_points`: 4–8 control points (height as a fraction of the vase, radius in mm) → smooth monotone cubic, used when `profile` is `custom`; the app has a draggable curve editor for it (M10)
- `style_mode` (custom profile only): `whole` = one set of surface settings (cross-section, ribs, flutes, ripples, twist) for the whole vase, `parts` = a separate set for each stretch of the curve between two points (`parts`, one entry per stretch; `part_blend_mm` sets how far one look fades into the next). In the app you click a numbered band on the curve, or its tab, and tweak that part

**Structure**
- `wall_mm`, `floor_mm`, `lip_thickness_mm`
- `cross_section`: round, or 3 to 12 sides (a dropdown rather than a `sides` number, so the form never offers 1 or 2)
- `corner_radius_mm` (rounds polygon corners)

**Surface effects** (all optional, stackable)
- `twist_deg_total` (twist along height)
- `ribs`: count, depth, `rib_profile` (round / sharp / sine)
- `waves`: horizontal ripples (`wave_amplitude_mm`, `wave_count`, `wave_phase_deg`)
- `fluting`: vertical grooves (`flutes`, `flute_depth_mm`), cut inwards with flat lands between them
- `voronoi/cell texture` (later)

**Print options**
- `vase_mode_friendly` (bool): single-perimeter-friendly geometry, no internal features; wall thickness set to a multiple of the line width
- `drain_hole_mm`, `foot_ring` (bool, raises the base slightly to avoid elephant foot)
- `watertight_insert` (bool): a thin inner liner option for real flowers (suggest printing in PETG, sealing, or using a glass insert)

**Meta**
- `resolution`: preview / standard / high (θ and z sampling counts)
- `seed` (only if random textures are added)

### 6.3 Algorithm (mesh-based)
1. Sample `z` (N_z rings) and `θ` (N_θ points).
2. Compute `R_outer(z, θ)` from profile × modulations.
3. Compute `R_inner` by offsetting along the surface normal (or radially for simple cases), clamp to ≥ `wall_mm`.
4. Triangulate outer surface, inner surface, lip ring, and floor cap; stitch into one closed mesh.
5. Validate; if `wall_mm` collides (modulation too deep), reduce amplitude or raise a clear error.

### 6.4 Presets
Ship 6–10 sellable presets (e.g. "Twisted Tulip", "Ribbed Cylinder", "Wavy Bottle")
as JSON. These double as **regression fixtures** and as **listing content**.

### 6.5 Definition of done (vase v1)
- All presets export valid STLs, pass validation, and have been **test-printed** at least once.
- Unit tests for each modulation and for parameter extremes.
- Gallery render + short README with recommended slicer settings.

---

## 7. API (FastAPI)

All paths are under `/api` (the UI dev server forwards `/api` to the API on port 8000).
**Built so far:** everything except `POST /validate`.

| Endpoint | Purpose |
|---|---|
| `GET /generators` | List generators (id, name, version) |
| `GET /generators/{id}/schema` | JSON Schema of parameters |
| `GET /generators/{id}/presets` | Named presets (only the values each one changes; the rest is the defaults) |
| `GET /generators/{id}/presets/{name}/image` | The gallery picture of a preset (PNG; 404 until `python cli/main.py gallery <id>` has drawn it) |
| `POST /generators/{id}/preview` | Params → lightweight mesh (low-res, for live preview) |
| `POST /generators/{id}/check` | Params → printability report (issues + measurements), the quick version made at preview resolution |
| `POST /generators/{id}/export/stl` | Params → the STL file, built at full resolution. Runs the full check first and answers `422` ("Export blocked: ...") when it finds an error |
| `POST /generators/{id}/export/collage` | Params → one PNG with the model from every direction and its measurements |
| `POST /validate` | Upload STL → validation report (handy for third-party models). Planned |

Preview returns a compact binary mesh for speed (format in `api/preview.py`: two uint32 counts, float32 vertices, uint32 triangle indices); exports return STL/3MF.
Preview and export share the same code path, only resolution differs: the preview caps `segments` at 96 and `rings` at 64 (`PREVIEW_CAPS`).
Settings that are out of range or do not fit (too wide, walls too thin) answer `422` with a plain-language message that the UI shows.
Downloads are named from the settings, so the same settings always give the same name (`vase-3fa91c20.stl`, `vase-3fa91c20-views.png`). Why there is a quick check and a full check, and why the views image is drawn on the server: `docs/decisions/0002-export-checks-and-views-image.md`.

---

## 8. Web UI

**Principles**
- UI is **generated from the JSON Schema** → new generators appear automatically.
- 3D viewer first, controls second; keep it fast (debounced regeneration, Web Worker or API call).

**Layout**
```
┌───────────────┬─────────────────────────────┬──────────────┐
│ Generators    │       3D viewport           │  Parameters  │
│  (sidebar)    │  orbit, zoom, grid, scale   │  (auto form) │
│               │                             │  Presets     │
│               │                             │  Validation  │
│               │                             │  [Export STL]│
└───────────────┴─────────────────────────────┴──────────────┘
```

**Checks and export (M7).** The Checks section shows the report for the current settings (status, each error or
warning in words, and size, volume, thinnest wall, base contact, overhangs, triangles). It reruns about 0.7 s after the
settings stop changing and keeps the last report on screen, dimmed, while it does. **Export STL** is disabled while the
report has errors; the API makes the final decision with the full check. **Download views (PNG)** saves the collage
described below.

**Built progressively (see roadmap):** empty shell → generator list → schema-driven
form → 3D preview → export → validation panel → presets → curve editor → polish.

### 8.0 Printer profiles

The printer is described in `config/printers.json`. The shipped, active profile is the **Bambu Lab A1 mini** (0.4 mm nozzle, Bambu PLA Basic):
build volumes `wide` 180 x 150 x 100 mm and `tall` 100 x 150 x 180 mm (the design boxes the presets use) and `full` 180 x 180 x 180 mm (the
printer's real volume), nozzle, layer height, material and the safety margin (5 mm per side, so models stay 10 mm inside every box).
A generic profile is kept in the file too.
Edit the file to match your printer or add a profile and set `active`; no code change. `python cli/main.py printers` shows what is
loaded, `GET /api/printer` serves it, and a mistake in the file stops the start with a message naming the field. `PG_PRINTER` and
`PG_PRINTERS_FILE` pick another profile or file for one run. See `docs/decisions/0007-printer-profiles.md`.

The profile also holds the slicer-like settings (wall lines, infill, speeds, minimum layer time, first layer) and an optional filament price per
kg that feed the **print estimate** (time, filament length and weight, cost) in the checks panel and the views image. It is a formula, not a
slicer, and it is labelled as an estimate. For the A1 mini it was **fitted against 26 real slices** with Bambu's own default profiles: time
is typically within 6 % (worst 17 %), weight within 2.5 % (worst 11 %). See `docs/decisions/0012-a1-mini-profile-and-calibrated-estimates.md`
(what it was fitted to, how accurate it is, how to calibrate further) and `0008` for the formula. Do not quote it to a customer as a promise.

### 8.0.1 Print advice

Next to the checks and the estimate, the panel gives **print advice** (`core/parametric_generator/advice.py`): whether supports are
needed and about how many grams, a better orientation when turning the model (upside down, on its side, on a big flat face) saves
a clear amount of support, and for open containers whether the shape could print in **vase (spiral) mode**. It is advice from the
mesh alone: it never turns the report into an error and never blocks an export. See `docs/decisions/0009-print-fit-advice.md`.

### 8.0.2 My designs

The **My designs** section (above the presets) keeps your own settings: type a name, press Save, and the current settings are written to
`designs/<generator>/<name>.json`. Click a design to bring it back; **Update** replaces its settings with the current ones, **Rename** and
**Delete** do what they say. Designs are plain JSON files (see `docs/decisions/0010-saved-designs.md`), checked with the generator before saving,
and marked when they were saved with an older version of the generator. Set `PG_DESIGNS_DIR` to keep them elsewhere.

### 8.1 The views image (collage)

`core/parametric_generator/collage.py` draws one PNG (2800 × 1850 px): an isometric view with a measurements table, and the
six straight-on views (front, right, back, left, top, bottom). The six share one scale and carry dimension lines for the overall
size. The front and right views also mark the width at the base, the widest point and the top (a straight cylinder gets a single
"width" marker). The header shows the generator, its settings and the checks result. It needs only Pillow and numpy.
Use it from the UI, from `POST /generators/{id}/export/collage`, or from the command line (`python cli/main.py collage ...`).
It is meant to double as listing material (M18).

---

## 9. Collaboration workflow (humans + AIs)

1. **Everything lives in one repo.** Branch per task: `gen/<name>`, `core/<topic>`, `ui/<topic>`.
2. **Small issues with acceptance criteria**, e.g. "Add `waves` modulation to the vase; amplitude 0–10 mm; tests for amplitude 0, max, and with twist."
3. **Pull requests only**; CI must be green; one reviewer (you) approves.
4. **`AGENTS.md`** tells any AI agent: the contract, how to run tests, folders it may edit, folders it must not touch (core API changes need an issue first), and the definition of done.
5. **Tests are the judge.** Agents don't claim "it works", they show a passing test and a gallery render.
6. **Versioning:** each generator has a `version`; changing geometry bumps it and updates reference fixtures deliberately.
7. **Decision log:** `docs/decisions/NNNN-title.md` for architectural choices, so a new contributor (or a fresh AI session) gets context fast.

### `AGENTS.md` outline
- Project summary and the generator contract (link to section 4)
- Setup and commands: `make setup`, `make test`, `make lint`, `make dev`
- Coding standards: type hints, ruff, mm units, no global state
- What a PR must include: code, tests, preset, README entry, gallery render
- Do-not list: changing the contract, adding heavy dependencies without an issue, committing large binaries outside `gallery/`

### 9.1 Sharing the project as a zip (pack / apply / undo)

When you work with an AI or developer by passing a zip back and forth, use
`tools/share_sync.py` (Python 3.9+, nothing to install). Full guide: `tools/README.md`.

```bash
python tools/share_sync.py pack                          # 1. make a clean zip to share
# ... the other side works and sends back updated.zip ...
python tools/share_sync.py apply updated.zip --dry-run   # 2. preview where each file will go
python tools/share_sync.py apply updated.zip             # 3. apply (asks first, backs up first)
python tools/share_sync.py undo                          # 4. revert the last apply if needed
```

- **pack** includes source, tests, docs, presets, configs and lockfiles, and leaves out
  dependencies, builds, caches, git history, exported models, big files and secrets.
- **apply** copies each file from the zip to the same relative path in the project. New files
  are created and changed files are replaced. Files the sender did not touch are ignored, so your
  newer local edits are never overwritten by an old copy. Files changed on both sides are reported
  as conflicts and skipped. Unsafe paths, secrets and dependency folders are blocked.
- A `DELETED.txt` in the zip lists files to remove.
- Every replaced or deleted file is backed up in `.share-backups/`, and **undo** restores it.

Rules for the AI side are in `AGENTS.md` ("Returning your work as a zip").

---

## 10. Testing and CI

- **Unit tests:** parameter validation, each modulation, profile splines.
- **Property tests (hypothesis):** random valid params → always watertight, positive volume, fits bounding box.
- **Golden tests:** preset → volume, bounding box and triangle count within tolerance (not byte-exact STL).
- **Generator smoke test:** CI auto-discovers every generator and exports all its presets.
- **Frontend:** component tests + one end-to-end test (load → change slider → export).
- **CI pipeline:** lint → type check → tests → export artifacts (STLs attached to the run).

---

## 11. Roadmap

Each milestone is small, shippable, and reviewable on its own.

| # | Milestone | Outcome |
|---|---|---|
| **M0** ✅ | Repo scaffold | Folder layout, tooling, `AGENTS.md`, this README (CI still to add) |
| **M1** ✅ | Core contract + validation | `Generator`, registry, `validate.py` (all checks in section 5), STL export, tests |
| **M2** ✅ | Vase v0 (CLI only) | Six profiles, wall, floor, ribs, twist, nine presets, exports valid STL. Presets still need test prints (physical) |
| **M3** ✅ | **Empty UI shell** | Vite + React app, layout with empty panels, dark/light theme, no logic |
| **M4** ✅ | API + generator list | UI sidebar lists generators from the API |
| **M5** ✅ | Schema-driven form | Sliders/inputs auto-built from JSON Schema (number, integer, enum, boolean), reset to defaults, range clamping |
| **M6** ✅ | 3D preview | Live mesh in viewport, orbit controls, grid, scale indicator |
| **M7** ✅ | Export + validation panel | Download STL (refused on errors), checks panel with errors, warnings and measurements, views image (collage) with dimensions |
| **M8** ✅ | Vase modulations | Twist, ribs, waves (ripples), fluting, polygonal cross-sections with rounded corners; vase v0.3.0 with eight new presets |
| **M9** ✅ | Presets + gallery | Preset picker with pictures in the app, gallery pictures of every preset (`python cli/main.py gallery <id>`), a test that fails when a picture is out of date. The preset pack still needs test prints (physical) |
| **M10** ✅ | Profile curve editor | Drag control points to shape the vase; `custom` profile (vase v0.4.0; v0.5.0 adds styling it part by part, `docs/decisions/0011-part-styles.md`), `show_when` for fields that only apply to some choices |
| **M11** ✅ | Printer profiles | A printer is a named profile (build volume, nozzle, layer height, material), kept in a file you can edit; `build_volume` choices come from it instead of a hard-coded list; the 180 x 150 x 100 mm box stays the default |
| **M12** ✅ | Print estimates | Estimated print time, filament length, weight and cost for a printer profile, shown in the checks panel and in the views image; numbers are estimates and say so. The shipped profile is the Bambu Lab A1 mini, with speeds and the cooling slow-down fitted to real slices (0012) |
| **M13** ✅ | Print-fit advice | Slicer-style hints: overhang and support estimate, best orientation (lay-flat suggestion), and "will it print in vase (spiral) mode" (single wall, wall vs nozzle width); advice, never an error |
| **M14** ✅ | Saved designs | Save the current settings as your own named design (a small JSON file, versioned with the generator), reopen, rename, delete; designs sit beside the built-in presets in the picker |
| **M15** | Undo and compare | Undo/redo of every setting change (including curve points), and compare two designs side by side (two previews plus a table of differing settings and measurements) |
| **M16** | Design files and sharing | Export/import a design as one file (settings, generator version, printer profile), opens with a clear message when the generator version is newer or older; copyable link for the web app |
| **M17** | Second generator | Proves the plugin model (e.g. ornament or lamp shade); uses printer profiles, estimates, saved designs and compare from day one |
| **M18** | Selling toolkit | Batch export of size variants, listing images, license template |

---

## 12. Selling notes

- **Originality:** only original designs; avoid trademarked or licensed characters.
- **License:** write a clear buyer license (personal use vs. commercial printing).
- **Quality sells:** test-print every preset, photograph real prints, list recommended
  material, layer height, and nozzle size.
- **AI-generated content:** copyright protection for purely AI-generated output is
  uncertain in many places, so keep meaningful human design decisions in your
  presets and keep your own records of that work.
- **Platforms:** Etsy, Cults3D, MyMiniFactory, Printables, or your own store.

---

## 13. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Non-manifold meshes at extreme params | Validation gate, parameter limits, property tests |
| Wavy/twisted walls too thin | Clamp modulation depth against `wall_mm`; clear error messages |
| Slow previews | Low-res preview path, debounce, cache by param hash |
| AI contributors drifting from conventions | `AGENTS.md`, strict contract, CI enforcement, small PRs |
| Scope creep into "real CAD" | Keep the non-goals list; every new feature must be a generator or a core utility |

---

## 14. Getting started

Current state: **M0, M1, M3, M4, M5, M6, M7, M8, M9 and M10 are done** (scaffold, core contract and validation, empty UI shell, generator list from the API, settings form, live 3D preview, checks panel and export, preset picker and gallery, profile curve editor) and **M2 is done** (vase generator with six profiles, polygon cross-sections, ribs, flutes, ripples, a custom profile curve that can be styled part by part, and twenty presets, CLI, tests; test prints still pending).
The UI lists generators, offers each generator's presets as a picture grid (one click fills the form), builds the settings form from the schema, and shows a live 3D preview that updates as you change the settings (orbit with the mouse, 10 mm grid, print bed outline, model size). The Checks section shows errors, warnings and measurements, **Export STL** downloads the file, and **Download views (PNG)** saves an image of the model from every direction with its measurements.

```bash
cd web
npm install
npm run dev        # UI on http://localhost:5173
npm run build      # type-check + production build
npm test            # unit tests (vitest)
```

Sharing the project as a zip and applying an updated one: see section 9.1.

Python side (needs Python 3.10+):

```bash
pip install -r requirements.txt     # or: make py-setup
python -m pytest                    # or: make test
python cli/main.py list
python cli/main.py export vase --preset twisted-tulip -o out/tulip.stl
python cli/main.py export vase --set height_mm=150 --set ribs=10 -o out/custom.stl
python cli/main.py collage vase --preset twisted-tulip -o out/tulip-views.png   # the views image from the command line
python cli/main.py export vase --set build_volume=wide --set base_radius_mm=60 --set height_mm=60 -o out/wide.stl
```

See the generator in the web app (two terminals, from the project root):

```bash
make api-dev                         # terminal 1: API on http://localhost:8000
cd web && npm install && npm run dev # terminal 2: UI on http://localhost:5173
```

The sidebar lists the generators the API finds in `generators/`. API docs: http://localhost:8000/docs

---

## 15. Next step

Test-print the vase presets (M2 definition of done), and look at their views images and checks. Then **M15** (undo and compare), the next of the design-workflow milestones (M14 to M16; print readiness M11 to M13 and saved designs M14 are done) that come before the second generator (**M17**) and the selling toolkit (**M18**).
