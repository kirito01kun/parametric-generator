# AGENTS.md

Rules for AI agents and contributors working on Parametric Generator.
Read `README.md` first: it is the source of truth for architecture and roadmap.

## Project in one paragraph
Parametric Generator turns parameters into print-ready STL files (FDM). Each
decoration type is a *generator* plugin. The web UI is built from each generator's
parameter schema, so adding a generator never needs UI code.

## Current state
M0 (scaffold) and M3 (empty UI shell) are done. `core/`, `api/`, `cli/` and
`generators/` are placeholders. Work follows the roadmap in README section 11,
one milestone per pull request.

## Commands
- `make web-setup` — install web dependencies
- `make web-dev` — run the UI on http://localhost:5173
- `make web-build` — type-check and build the UI

## Rules
1. All geometry is in millimetres, Z-up, bottom of the model on Z = 0.
2. A generator returns one watertight, manifold mesh and is deterministic.
3. Do not change the generator contract (README section 4) without an issue and a decision note in `docs/decisions/`.
4. No new heavy dependencies without an issue.
5. Do not commit large binaries outside `gallery/`.
6. Keep pull requests small: one milestone item or one feature.

## A pull request must include
- Code, tests, and a short note on what changed
- For generators: a preset file, a README entry and a gallery render
- A passing build (`make web-build` for UI changes)

## UI conventions
- Components live in `web/src/components/`, one per file.
- Colors, spacing and type come from CSS variables in `web/src/styles.css`. Do not hard-code colors.
- Panels must show a helpful empty state, never a blank area.
- Keep keyboard focus visible and respect `prefers-reduced-motion`.
