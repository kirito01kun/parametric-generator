# Collaboration: humans and AI agents

1. **Everything lives in one project folder** (a git repository when it is under git; otherwise it is passed around as a zip, see below).
2. **Small issues with acceptance criteria**, e.g. "Add `waves` modulation to the vase; amplitude 0–10 mm; tests for amplitude 0, max, and with twist."
3. **Small changes, one at a time**: one feature or one generator per change; the Python and web tests must pass (`make test`, `make web-test`, `make web-build` for UI changes) before it is applied.
4. **`AGENTS.md`** tells any AI agent: the contract, how to run tests, folders it may edit, folders it must not touch (core API changes need an issue first), and the definition of done.
5. **Tests are the judge.** Agents don't claim "it works", they show a passing test and a gallery render.
6. **Versioning:** each generator has a `version`; changing geometry bumps it and updates reference fixtures deliberately.
7. **Decision log:** `docs/decisions/NNNN-title.md` for architectural choices, so a new contributor (or a fresh AI session) gets context fast.

## What AGENTS.md covers
- Project summary and the generator contract (link to `docs/architecture.md`)
- Commands (`make test`, `make web-test`, `make api-dev`, `python cli/main.py ...`)
- Rules: the print box, millimetres and Z-up, one watertight mesh, no contract changes or heavy dependencies without a decision note
- What a change must include: code, tests, a preset file, the generator's README and the gallery pictures
- How to return work as a zip

## Sharing the project as a zip (pack / apply / undo)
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
