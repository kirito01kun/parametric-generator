# 0016: Undo and redo of the settings

Date: 2026-12-21. Status: accepted and built.

## Context
Dragging sliders and trying presets makes it easy to lose a good setting. Undo/redo was dropped with the milestones (0013) and is now added on request.

## Decisions
1. **UI state only.** The history lives in the web app (`web/src/history.ts`, used by `useParameters`). No API, contract or saved-design change.
2. **What is a step.** One change to a setting; picking a preset or a saved design; Reset. Quick successive changes to the same setting (800 ms) merge,
   so a slider drag is one step. A change after an undo clears the redo steps. Changes that do not alter the values add no step.
3. **Limits are not steps.** When another build volume changes the size limits, the values pulled back inside them replace the current values without a step.
4. **Fresh start.** Picking another generator or reloading the settings clears the history. At most 100 steps are kept.
5. **Controls.** Undo and Redo buttons beside Reset, and Ctrl/Cmd+Z, Ctrl/Cmd+Shift+Z, Ctrl+Y. Text and number inputs keep the browser's own undo.

## Consequences
- Undoing a build volume change restores the old volume; the limits then reload and clamp the values again (no step).
- Not covered: comparing designs, and history across page reloads.
