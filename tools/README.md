# tools/

Helper scripts. They need only Python 3.9+ (no packages to install).

## share_sync.py: two-way zip sync

Use it to hand the project to an AI (or another developer) as a zip, then bring their
updated zip back into your project safely.

```
python tools/share_sync.py pack                 # project -> zip to share
python tools/share_sync.py apply updated.zip    # updated zip -> your project
python tools/share_sync.py undo                 # revert the last apply
```

Shortcuts: `make share`, `make apply ZIP=updated.zip`, `make undo`.

### 1. Pack: send the project out

```
python tools/share_sync.py pack
python tools/share_sync.py pack -o my-share.zip     # choose the file name
python tools/share_sync.py pack --list              # preview, no zip is made
python tools/share_sync.py pack --max-file-mb 2     # change the per-file size limit (default 1 MB)
```

The zip is created next to the project folder as `parametric-generator-share-<date-time>.zip`.

**Included:** source code, tests, docs, presets, configs, lockfiles, `README.md`, `AGENTS.md`,
small images in `gallery/`.

**Excluded:** `node_modules`, `dist`, `.venv`, caches, `.git`, editor folders, `out/` and
`exports/`, exported models (`.stl`, `.3mf`, `.step`, `.obj`, `.glb`, `.gcode`), other zips,
videos, files over the size limit, and anything that looks like a secret (`.env`, `*.pem`,
`*.key`, `credentials*.json` ...). Secrets are listed in a warning so you know they were left out.

Inside the zip, `.share-manifest.json` records a fingerprint of every file at pack time.
Leave it in: it is how `apply` later tells what the other side really changed.

Tip: give the AI one clear task along with the zip, for example
"Add a picture-frame generator as described in docs/adding-a-generator.md, follow AGENTS.md, add tests, send back a zip."

### 2. Apply: bring the updated zip back

```
python tools/share_sync.py apply updated.zip --dry-run   # look at the plan, change nothing
python tools/share_sync.py apply updated.zip             # show the plan, ask, then apply
python tools/share_sync.py apply updated.zip --diff      # also show text diffs
python tools/share_sync.py apply updated.zip --yes       # no confirmation prompt
python tools/share_sync.py apply updated.zip --force     # also overwrite conflicts
```

The script reads the zip, finds the project folder inside it, and puts each file in the same
relative location in your project. It prints a plan first:

| Label | Meaning | What happens |
|---|---|---|
| NEW | File does not exist locally | Created |
| MODIFIED | Sender changed it, you did not | Overwritten |
| CONFLICT | You **and** the sender changed it since the pack | Skipped (use `--force` to take the zip's version) |
| DELETE | Listed in `DELETED.txt` inside the zip | Deleted |
| Untouched by the sender | Same as when you packed it | Ignored, so your newer local edits are never overwritten by an old copy |
| Unchanged | Already identical (line endings ignored) | Ignored |
| Blocked | Unsafe or unwanted (see below) | Ignored, with the reason shown |

**Safety:**
- Every overwritten or deleted file is first copied to `.share-backups/<date-time>/`.
- Paths with `..`, absolute paths, symlinks, secrets (`.env`, keys), dependency folders
  (`node_modules`), build output and exported model files are blocked, even if the zip contains them.
- A zip with more than 5,000 files or 100 MB unpacked is refused.
- A zip that does not look like this project (no `README.md`, `web/`, `core/` ... at its root) is refused.
- Without the manifest (for example the sender dropped it), every difference counts as a change and
  your local edits cannot be protected, so the script warns you. Use `--dry-run` and `--diff` then.
- If you have uncommitted git changes, the script reminds you to commit first. A commit before
  `apply` makes `git diff` show exactly what changed.

**Deleting files:** a zip cannot say "this file was removed" by itself. To delete files, the sender
adds a `DELETED.txt` at the project root of the zip, one path per line:

```
# paths relative to the project root
generators/old_idea/generator.py
docs/outdated.md
```

### 3. Undo

```
python tools/share_sync.py undo
```

Restores the files saved by the last `apply` and removes the files it created. Run it again to
step back through earlier applies. Backups live in `.share-backups/` (ignored by git and never packed).

### Typical round trip

1. `git commit` your work.
2. `python tools/share_sync.py pack` and send the zip with a task description.
3. Receive `updated.zip`.
4. `python tools/share_sync.py apply updated.zip --dry-run --diff`, read the plan.
5. `python tools/share_sync.py apply updated.zip`, confirm.
6. Run the tests or `make web-build`, review with `git diff`, then commit.
7. Not happy? `python tools/share_sync.py undo`.
