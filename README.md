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
└─ gallery/                   # Reference renders/STLs used by reviewers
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
- `profile_points`: 4–8 control points (z, radius) → smooth spline (UI: draggable curve editor later; sliders first)
- `profile_preset`: bulb, cylinder, amphora, bottle, tapered, hourglass

**Structure**
- `wall_mm`, `floor_mm`, `lip_thickness_mm`
- `sides`: 0 = round, 3–12 = polygonal cross-section
- `corner_radius_mm` (rounds polygon corners)

**Surface effects** (all optional, stackable)
- `twist_deg_total` (twist along height)
- `ribs`: count, depth, `rib_profile` (round / sharp / sine)
- `waves`: horizontal ripples, amplitude, frequency, phase
- `fluting`: vertical grooves, count, depth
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
**Built so far:** the first four. The rest are planned.

| Endpoint | Purpose |
|---|---|
| `GET /generators` | List generators (id, name, version) |
| `GET /generators/{id}/schema` | JSON Schema of parameters |
| `GET /generators/{id}/presets` | Named presets |
| `POST /generators/{id}/preview` | Params → lightweight mesh (low-res, for live preview) |
| `POST /generators/{id}/export?format=stl` | Params → final file + validation report |
| `POST /validate` | Upload STL → validation report (handy for third-party models) |

Preview returns a compact binary mesh for speed (format in `api/preview.py`: two uint32 counts, float32 vertices, uint32 triangle indices); exports return STL/3MF.
Preview and export share the same code path, only resolution differs: the preview caps `segments` at 96 and `rings` at 64 (`PREVIEW_CAPS`).
Settings that are out of range or do not fit (too wide, walls too thin) answer `422` with a plain-language message that the UI shows.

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

**Built progressively (see roadmap):** empty shell → generator list → schema-driven
form → 3D preview → export → validation panel → presets → curve editor → polish.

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
| **M7** | Export + validation panel | Download STL, show errors/warnings |
| **M8** | Vase modulations | Twist, ribs, waves, fluting, polygonal sides (one PR each) |
| **M9** | Presets + gallery | Preset picker, sellable preset pack, rendered previews |
| **M10** | Profile curve editor | Drag control points to shape the vase |
| **M11** | Second generator | Proves the plugin model (e.g. ornament or lamp shade) |
| **M12** | Selling toolkit | Batch export of size variants, listing images, license template |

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

Current state: **M0, M1, M3, M4, M5 and M6 are done** (scaffold, core contract and validation, empty UI shell, generator list from the API, settings form, live 3D preview) and **M2 is done** (vase generator with six profiles and nine presets, CLI, tests; test prints still pending).
The UI lists generators, builds the settings form from the schema, and shows a live 3D preview that updates as you change the settings (orbit with the mouse, 10 mm grid, print bed outline, model size). Export and the checks panel are next (M7).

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

Test-print the vase presets (M2 definition of done). Then **M7**: export and the validation panel (`POST /generators/{id}/export?format=stl` returning the file and the validation report, a working Export STL button, errors and warnings shown in the Checks section).
