# Architecture

How the parts fit together. The generators themselves are documented in their own folders (`generators/<id>/README.md`);
the choices behind the design are in `docs/decisions/`. Start with `README.md` for the overview.

## 1. Tech stack

| Layer | Choice | Why |
|---|---|---|
| Language (core) | **Python 3.11+** | Best CAD/mesh ecosystem, easy for AI agents |
| Fast parametric surfaces | **numpy + trimesh** (`manifold3d` for booleans only if a generator needs it, with an issue first) | Fast enough for live preview, watertight by construction |
| Solid modelling (when needed) | **build123d** (OpenCascade), not used yet | Text, fillets, STEP export, complex booleans |
| API | **FastAPI** + Pydantic | Schemas for free, auto docs, easy testing |
| Frontend | **React + Vite + TypeScript + three.js (react-three-fiber)** | Standard, great 3D viewer support |
| Tests | **pytest**, **vitest** | |

**Key design decision — hybrid geometry.** Vases are surfaces of revolution with
modulation (twist, ribs, waves). Building these as a parametric mesh
`r(z, θ)` with numpy is fast (live preview in milliseconds) and closed/watertight by
construction. OpenCascade booleans are slower and can fail on wavy surfaces. So:
use **mesh-based generation for the body**, and **build123d only for features that
need it** (engraved text, fillets, hanging loops, STEP export).

Not set up yet: linting, type checking of the Python code, and CI (`make test` and `make web-test` are run by hand). Add them with an issue.


## 2. Repository layout

```
parametric-generator/
├─ README.md                   # Overview, the generator list, getting started
├─ AGENTS.md                   # Rules for AI agents and new contributors
├─ requirements.txt, pytest.ini, Makefile
├─ core/                       # Shared library (no UI, no web)
│  ├─ parametric_generator/
│  │  ├─ contract.py           # Generator base class
│  │  ├─ registry.py           # Auto-discovers generators/<id>/generator.py
│  │  ├─ validate.py           # Printability checks (section 4)
│  │  ├─ report.py             # check(): validation + estimate + advice in one report
│  │  ├─ build_volume.py       # Print box variants and the safe size
│  │  ├─ printers.py           # Printer profiles read from config/printers.json
│  │  ├─ estimate.py           # Rough print time, filament and cost
│  │  ├─ advice.py             # Supports, orientation and vase-mode hints
│  │  ├─ designs.py            # The person's saved designs (designs/<id>/*.json)
│  │  ├─ export.py, collage.py, gallery.py   # STL, views image, preset pictures
│  │  └─ curves.py, outline.py # Shared maths for profile curves and outlines
│  └─ tests/
├─ generators/                 # One folder per generator (the plugin area)
│  ├─ vase/                    # generator.py, presets.json, README.md, tests/
│  └─ _template/               # Reserved for a copy-me skeleton (see docs/adding-a-generator.md)
├─ config/printers.json        # Printer profiles (build volumes, nozzle, material, print settings)
├─ designs/                    # Saved designs, created on first save (user data)
├─ api/                        # FastAPI app (main.py, preview.py, tests/)
├─ web/                        # React UI (src/, components/)
├─ cli/main.py                 # list, export, collage, gallery, printers
├─ gallery/<generator>/        # One picture per preset, drawn by `python cli/main.py gallery <id>`
├─ tools/                      # share_sync.py (zip pack / apply / undo)
└─ docs/                       # This file, adding-a-generator.md, collaboration.md, selling-notes.md, decisions/
```

## 3. The generator contract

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


## 4. Validation (printability gate)

`core/parametric_generator/validate.py` runs on every generated mesh and returns a report that the
UI shows and the export gate enforces:

| Check | Rule (FDM defaults, configurable) |
|---|---|
| Watertight / manifold | Must pass |
| No degenerate/duplicate faces | Must pass |
| Positive volume, correct normals | Must pass |
| Flat bottom on Z=0 | Contact area ≥ threshold |
| Minimum wall thickness | ≥ 2 × nozzle width (default 0.8 mm) |
| Overhang angle | Warn above 45° (allow per-generator override, e.g. vase-mode shapes) |
| Size limit | Whole model inside the print box with 2.5 mm to spare on every side. The box depends on the build volume variant: `wide` 180 × 150 × 100 mm (at most 175 × 145 × 95) or `tall` 100 × 150 × 180 mm (at most 95 × 145 × 175). Error, not a warning |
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
| `too_big` | error | Larger than the safe size of the chosen variant (`safe_size(name)`; 175 × 145 × 95 mm for the default `wide`, `SAFE_MAX_SIZE_MM`) |
| `too_many_triangles` | warning | Triangle budget |

The wall and overhang limits are keyword arguments of `validate()` (`min_wall_mm`,
`overhang_limit_deg`, ...), so a caller can loosen or skip them (for example
`overhang_limit_deg=None` for vase-mode shapes) without changing the generator contract.
If the geometry is already broken (open, inside-out, degenerate), the wall and overhang checks are skipped.

Beyond the gate, the same report carries a **print estimate** (`estimate.py`, `docs/decisions/0008-print-estimates.md`,
`0012-a1-mini-profile-and-calibrated-estimates.md`) and **print advice** (`advice.py`, `0009-print-fit-advice.md`). Neither is
ever an error.

## 5. API (FastAPI)

All paths are under `/api` (the UI dev server forwards `/api` to the API on port 8000).
**Built so far:** everything except `POST /validate`, plus `GET /printer`, `GET /printers` and the saved-designs endpoints below.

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

Saved designs (`docs/decisions/0010-saved-designs.md`): `GET` and `POST /generators/{id}/designs`, `PUT` and `DELETE /generators/{id}/designs/{design_id}`.
Printer profile: `GET /printer` (the active one) and `GET /printers`.

## 6. Web UI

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

**Undo and redo.** Undo, Redo and Reset sit in the Settings header (Ctrl/Cmd+Z, Ctrl/Cmd+Shift+Z, Ctrl+Y). The history is UI state in
`web/src/history.ts`; a slider drag is one step, a preset, saved design or Reset is one step (`docs/decisions/0016-undo-redo.md`).

**Checks and export.** The Checks section shows the report for the current settings (status, each error or
warning in words, and size, volume, thinnest wall, base contact, overhangs, triangles). It reruns about 0.7 s after the
settings stop changing and keeps the last report on screen, dimmed, while it does. **Export STL** is disabled while the
report has errors; the API makes the final decision with the full check. **Download views (PNG)** saves the collage
described below.

### 6.1 Printer profiles

The printer is described in `config/printers.json`. The shipped, active profile is the **Bambu Lab A1 mini** (0.4 mm nozzle, Bambu PLA Basic):
build volumes `wide` 180 x 150 x 100 mm and `tall` 100 x 150 x 180 mm (the printer's 180 mm cube, used in the two orientations the generators offer), nozzle, layer height, material and the safety margin (2.5 mm per side, so models
are at most 175 x 145 x 95 mm wide or 95 x 145 x 175 mm tall; `docs/decisions/0014-print-envelope-and-margin.md`).
A generic profile is kept in the file too.
Edit the file to match your printer or add a profile and set `active`; no code change. `python cli/main.py printers` shows what is
loaded, `GET /api/printer` serves it, and a mistake in the file stops the start with a message naming the field. `PG_PRINTER` and
`PG_PRINTERS_FILE` pick another profile or file for one run. See `docs/decisions/0007-printer-profiles.md`.

The profile also holds the slicer-like settings (wall lines, infill, speeds, minimum layer time, first layer) and an optional filament price per
kg that feed the **print estimate** (time, filament length and weight, cost) in the checks panel and the views image. It is a formula, not a
slicer, and it is labelled as an estimate. For the A1 mini it was **fitted against 26 real slices** with Bambu's own default profiles: time
is typically within 6 % (worst 17 %), weight within 2.5 % (worst 11 %). See `docs/decisions/0012-a1-mini-profile-and-calibrated-estimates.md`
(what it was fitted to, how accurate it is, how to calibrate further) and `0008` for the formula. Do not quote it to a customer as a promise.

### 6.2 Print advice

Next to the checks and the estimate, the panel gives **print advice** (`core/parametric_generator/advice.py`): whether supports are
needed and about how many grams, a better orientation when turning the model (upside down, on its side, on a big flat face) saves
a clear amount of support, and for open containers whether the shape could print in **vase (spiral) mode**. It is advice from the
mesh alone: it never turns the report into an error and never blocks an export. See `docs/decisions/0009-print-fit-advice.md`.

### 6.3 My designs

The **My designs** section (above the presets) keeps your own settings: type a name, press Save, and the current settings are written to
`designs/<generator>/<name>.json`. Click a design to bring it back; **Update** replaces its settings with the current ones, **Rename** and
**Delete** do what they say. Designs are plain JSON files (see `docs/decisions/0010-saved-designs.md`), checked with the generator before saving,
and marked when they were saved with an older version of the generator. Set `PG_DESIGNS_DIR` to keep them elsewhere.

### 6.4 The views image (collage)

`core/parametric_generator/collage.py` draws one PNG (2800 × 1850 px): an isometric view with a measurements table, and the
six straight-on views (front, right, back, left, top, bottom). The six share one scale and carry dimension lines for the overall
size. The front and right views also mark the width at the base, the widest point and the top (a straight cylinder gets a single
"width" marker). The header shows the generator, its settings and the checks result. It needs only Pillow and numpy.
Use it from the UI, from `POST /generators/{id}/export/collage`, or from the command line (`python cli/main.py collage ...`).
It is meant to double as listing material.

## 7. Testing and CI

The aim:

- **Unit tests:** parameter validation, each modulation, profile splines.
- **Property tests (hypothesis):** random valid params → always watertight, positive volume, fits bounding box.
- **Golden tests:** preset → volume, bounding box and triangle count within tolerance (not byte-exact STL).
- **Generator smoke test:** CI auto-discovers every generator and exports all its presets.
- **Frontend:** component tests + one end-to-end test (load → change slider → export).
- **CI pipeline:** lint → type check → tests → export artifacts (STLs attached to the run).

Today: `make test` (pytest: contract, validation, every generator's presets and size limit, API, gallery freshness) and
`make web-test` (vitest). The property tests, the end-to-end test and CI are still wishes, not done.

## 8. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Non-manifold meshes at extreme params | Validation gate, parameter limits, property tests |
| Wavy/twisted walls too thin | Clamp modulation depth against `wall_mm`; clear error messages |
| Slow previews | Low-res preview path, debounce, cache by param hash |
| AI contributors drifting from conventions | `AGENTS.md`, strict contract, tests that check every generator, small changes |
| Scope creep into "real CAD" | Keep the non-goals list; every new feature must be a generator or a core utility |
