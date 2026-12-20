# 0013: The milestone roadmap ends; every generator documents itself

Date: 2026-12-20. Status: accepted. Supersedes the plan in 0006 (M15 to M18).

## Context
The project was built as a numbered roadmap (M0 to M14) to get one generator, the vase, and the tools around it (checks, estimates, advice,
presets, saved designs). The vase is finished for now, and M15 (undo and compare), M16 (design files and sharing), M17 (second generator) and
M18 (selling toolkit) will not be built as planned. Next come new generators: picture frames, then snack pots with lids. Documentation that is
organised around milestones, with a vase-heavy README, no longer fits.

## Decisions
1. **No more milestones.** Work is organised by generator and by feature, one at a time. The M-numbers remain only as history in the decision notes.
2. **The project README is an overview**: what it is, the generator table, getting started, where things live. It says nothing about the
   roadmap and nothing that only applies to one generator.
3. **Project-wide documentation lives in `docs/`**: `architecture.md` (stack, layout, contract, validation, API, UI), `adding-a-generator.md`,
   `collaboration.md`, `selling-notes.md`, and `decisions/`.
4. **Each generator documents itself** in `generators/<id>/README.md`, written from `docs/generator-readme-template.md`: what it makes, parts and
   print box, parameters, how it is built, presets, print tips, tests, status and ideas. The vase README now also holds the vase concept, algorithm and ideas that were in the project README.
5. **A change to a generator updates its README in the same change** (added to the rules in `AGENTS.md`). A new generator adds a row to the README table.
6. **Ideas that are dropped are written down, not deleted.** The unbuilt roadmap items are listed in the README under "Not built" so they can be picked up later.

## Consequences
- A new contributor (or a fresh AI session) reads `README.md`, `AGENTS.md`, then the one generator's folder.
- `docs/decisions/README.md` indexes the notes, because there are now more than a dozen.
