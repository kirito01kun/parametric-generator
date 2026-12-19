#!/usr/bin/env python3
"""Two-way zip sync for sharing this project with an AI or another developer.

  python tools/share_sync.py pack                # project  -> clean zip to share
  python tools/share_sync.py apply some.zip      # updated zip -> files in the project
  python tools/share_sync.py undo                # revert the last apply

Run `python tools/share_sync.py <command> --help` for options. See tools/README.md.
Needs only Python 3.9+, no extra packages.
"""
from __future__ import annotations

import argparse
import difflib
import fnmatch
import hashlib
import json
import os
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
NAME = ROOT.name
MANIFEST = ".share-manifest.json"   # written by pack, used by apply to detect real changes
DELETED_LIST = "DELETED.txt"        # optional file in a returned zip: one path per line to delete
BACKUP_DIR = ".share-backups"       # apply stores replaced files here so `undo` can restore them

DEFAULT_MAX_FILE_MB = 1.0
MAX_ZIP_ENTRIES = 5000
MAX_ZIP_TOTAL_MB = 100

# ---- What is never shared / never applied -------------------------------------------------
EXCLUDE_DIRS = [
    ".git", ".hg", ".svn", "node_modules", "dist", "build", ".next", ".vite", ".turbo",
    "coverage", ".venv", "venv", "env", "__pycache__", ".pytest_cache", ".mypy_cache",
    ".ruff_cache", ".tox", ".eggs", "*.egg-info", ".idea", ".vscode",
    "out", "exports", "output", "tmp", "temp", BACKUP_DIR,
]
EXCLUDE_FILES = [
    ".DS_Store", "Thumbs.db", "desktop.ini", "*.pyc", "*.pyo", "*.log", "*.swp", "*.tmp",
    "*.zip", "*.tar", "*.tar.gz", "*.7z", "*.rar",
    "*.stl", "*.3mf", "*.step", "*.stp", "*.obj", "*.glb", "*.gltf", "*.ply", "*.gcode",
    "*.mp4", "*.mov", "*.psd",
]
SECRET_PATTERNS = [
    ".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "*.crt", "id_rsa", "id_rsa.*",
    "id_ed25519", "id_ed25519.*", "credentials*.json", "secrets*.json", "*.secret", "*.secrets",
]
ALWAYS_INCLUDE = ["gallery/*.png", "gallery/*.jpg", "gallery/*.svg", "gallery/**/*.png",
                  "gallery/**/*.jpg", "gallery/**/*.svg"]


def _match(name: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatch(name, p) for p in patterns)


def block_reason(rel: str, size: int | None, max_bytes: int) -> str | None:
    """Return why a project-relative path must not be packed or applied, or None if fine."""
    parts = PurePosixPath(rel).parts
    if any(_match(p, EXCLUDE_DIRS) for p in parts[:-1]):
        return "excluded folder"
    name = parts[-1]
    if name == MANIFEST:
        return "internal file"
    if _match(name, SECRET_PATTERNS):
        return "looks like a secret"
    if _match(name, EXCLUDE_FILES) and not _match(rel, ALWAYS_INCLUDE):
        return "excluded file type"
    if size is not None and size > max_bytes:
        return f"too large ({size / 1_048_576:.1f} MB)"
    return None


def norm_hash(data: bytes) -> str:
    """Hash that ignores Windows/Unix line-ending differences for text files."""
    if b"\0" not in data[:8192]:
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def is_text(data: bytes) -> bool:
    return b"\0" not in data[:8192]


def human(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n} B"


def git_dirty() -> bool:
    if not (ROOT / ".git").exists():
        return False
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain"],
                             capture_output=True, text=True, timeout=10)
        return bool(out.stdout.strip())
    except Exception:
        return False


# ==========================================================================================
# pack
# ==========================================================================================
def collect(max_bytes: int):
    included: list[str] = []
    skipped: list[tuple[str, str]] = []
    secrets: list[str] = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        base = Path(dirpath)
        keep = []
        for d in sorted(dirnames, key=str.lower):
            rel = (base / d).relative_to(ROOT).as_posix()
            if (base / d).is_symlink():
                skipped.append((rel + "/", "symlink"))
            elif _match(d, EXCLUDE_DIRS):
                skipped.append((rel + "/", "excluded folder"))
            else:
                keep.append(d)
        dirnames[:] = keep
        for f in sorted(filenames, key=str.lower):
            p = base / f
            rel = p.relative_to(ROOT).as_posix()
            if p.is_symlink():
                skipped.append((rel, "symlink"))
                continue
            why = block_reason(rel, p.stat().st_size, max_bytes)
            if why:
                skipped.append((rel, why))
                if why == "looks like a secret":
                    secrets.append(rel)
            else:
                included.append(rel)
    return included, skipped, secrets


def cmd_pack(args) -> int:
    included, skipped, secrets = collect(int(args.max_file_mb * 1_048_576))
    if args.list:
        print("\n".join(included))
        print(f"\n{len(included)} files would be included.", file=sys.stderr)
        return 0

    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    out = Path(args.output) if args.output else ROOT.parent / f"{NAME}-share-{stamp}.zip"
    out = out.resolve()

    hashes = {rel: norm_hash((ROOT / rel).read_bytes()) for rel in included}
    manifest = {"project": NAME, "created": datetime.now().isoformat(timespec="seconds"),
                "files": hashes}
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for rel in included:
            zf.write(ROOT / rel, f"{NAME}/{rel}")
        zf.writestr(f"{NAME}/{MANIFEST}", json.dumps(manifest, indent=1))

    total = sum((ROOT / r).stat().st_size for r in included)
    print(f"Created: {out}")
    print(f"Files:   {len(included)}  (source {human(total)}, zip {human(out.stat().st_size)})")
    folders = sorted({r for r, w in skipped if w == "excluded folder"})
    if folders:
        print("Excluded folders: " + ", ".join(folders))
    for rel, why in skipped:
        if why not in ("excluded folder", "excluded file type"):
            print(f"  - skipped {rel}: {why}")
    if secrets:
        print("\nWARNING: these look like secrets and were NOT included:")
        for s in secrets:
            print(f"  - {s}")
    return 0


# ==========================================================================================
# apply
# ==========================================================================================
def safe_rel(raw: str) -> str | None:
    """Normalise a zip path to a safe project-relative posix path, or None if unsafe."""
    raw = raw.replace("\\", "/")
    if raw.startswith("/") or (len(raw) > 1 and raw[1] == ":"):
        return None
    parts = [p for p in PurePosixPath(raw).parts if p not in ("", ".")]
    if not parts or ".." in parts:
        return None
    return "/".join(parts)


def read_zip(path: Path):
    """Return (files {rel: bytes}, manifest dict|None, deletions [rel], problems [(path, why)])."""
    problems: list[tuple[str, str]] = []
    with zipfile.ZipFile(path) as zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        if len(infos) > MAX_ZIP_ENTRIES:
            sys.exit(f"Refusing: zip has more than {MAX_ZIP_ENTRIES} files.")
        if sum(i.file_size for i in infos) > MAX_ZIP_TOTAL_MB * 1_048_576:
            sys.exit(f"Refusing: zip expands to more than {MAX_ZIP_TOTAL_MB} MB.")

        entries = []
        for i in infos:
            raw = i.filename.replace("\\", "/")
            if raw.startswith("__MACOSX/") or PurePosixPath(raw).name == ".DS_Store":
                continue
            entries.append((i, raw))

        # Find the project folder inside the zip (the one holding the manifest, else the only top folder).
        prefix = ""
        manifests = [r for _, r in entries if r == MANIFEST or (r.endswith("/" + MANIFEST) and r.count("/") == 1)]
        if manifests:
            prefix = "" if manifests[0] == MANIFEST else manifests[0].split("/")[0] + "/"
        else:
            safe = [r for _, r in entries if safe_rel(r)]
            tops = {PurePosixPath(r).parts[0] for r in safe if len(PurePosixPath(r).parts) > 1}
            loose = any(len(PurePosixPath(r).parts) == 1 for r in safe)
            if len(tops) == 1 and not loose:
                prefix = next(iter(tops)) + "/"

        files: dict[str, bytes] = {}
        manifest = None
        deletions: list[str] = []
        for info, raw in entries:
            if prefix and not raw.startswith(prefix):
                problems.append((raw, "outside the project folder"))
                continue
            rel = safe_rel(raw[len(prefix):])
            if rel is None:
                problems.append((info.filename, "unsafe path"))
                continue
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                problems.append((rel, "symlink"))
                continue
            data = zf.read(info)
            if rel == MANIFEST:
                try:
                    manifest = json.loads(data.decode("utf-8"))
                except Exception:
                    problems.append((rel, "unreadable manifest (ignored)"))
                continue
            if rel == DELETED_LIST:
                for line in data.decode("utf-8", "replace").splitlines():
                    line = line.strip()
                    if line and not line.startswith("#"):
                        p = safe_rel(line)
                        if p:
                            deletions.append(p)
                        else:
                            problems.append((line, "unsafe path in DELETED.txt"))
                continue
            files[rel] = data
    return files, manifest, deletions, problems


def build_plan(files, manifest, deletions, max_bytes):
    base = (manifest or {}).get("files", {})
    plan = {"new": [], "modified": [], "conflict": [], "deleted": [],
            "unchanged": [], "untouched": [], "blocked": []}
    for rel, data in sorted(files.items()):
        why = block_reason(rel, len(data), max_bytes)
        if why:
            plan["blocked"].append((rel, why))
            continue
        zhash = norm_hash(data)
        local = ROOT / rel
        lhash = norm_hash(local.read_bytes()) if local.is_file() else None
        if rel in base and zhash == base[rel]:
            plan["untouched"].append(rel)           # AI did not change it: never overwrite local work
        elif lhash == zhash:
            plan["unchanged"].append(rel)
        elif lhash is None:
            plan["new"].append((rel, data))
        elif manifest and rel in base and lhash != base[rel]:
            plan["conflict"].append((rel, data))     # changed in the zip AND locally since pack
        elif manifest and rel not in base:
            plan["conflict"].append((rel, data))     # new in the zip but a different file exists locally
        else:
            plan["modified"].append((rel, data))
    for rel in sorted(set(deletions)):
        why = block_reason(rel, None, max_bytes)
        if why:
            plan["blocked"].append((rel, f"delete refused: {why}"))
        elif (ROOT / rel).is_file():
            plan["deleted"].append(rel)
    return plan


def show_plan(plan, manifest, show_diff: bool):
    def section(title, items, fmt=lambda x: x):
        if items:
            print(f"\n{title} ({len(items)})")
            for it in items:
                print("  " + fmt(it))

    section("NEW files", plan["new"], lambda x: x[0])
    section("MODIFIED files", plan["modified"], lambda x: x[0])
    section("CONFLICTS (changed locally AND in the zip; skipped unless --force)",
            plan["conflict"], lambda x: x[0])
    section("DELETE (listed in DELETED.txt)", plan["deleted"])
    section("Blocked", plan["blocked"], lambda x: f"{x[0]}: {x[1]}")
    print(f"\nUnchanged: {len(plan['unchanged'])}   Untouched by the sender: {len(plan['untouched'])}")
    if manifest is None:
        print("Note: no manifest in this zip, so every difference is treated as a change "
              "and local edits cannot be protected. Review the list above carefully.")
    if show_diff:
        for rel, data in plan["modified"] + plan["conflict"]:
            if not is_text(data) or not (ROOT / rel).is_file():
                continue
            old = (ROOT / rel).read_text(encoding="utf-8", errors="replace").splitlines()
            new = data.decode("utf-8", "replace").splitlines()
            diff = list(difflib.unified_diff(old, new, f"local/{rel}", f"zip/{rel}", lineterm=""))
            print("\n" + "\n".join(diff[:200]))
            if len(diff) > 200:
                print("... (diff truncated)")


def cmd_apply(args) -> int:
    zpath = Path(args.zip)
    if not zpath.is_file():
        sys.exit(f"Zip not found: {zpath}")
    files, manifest, deletions, problems = read_zip(zpath)
    roots = {"README.md", "AGENTS.md", "web", "core", "generators", "api", "cli", "docs"}
    if manifest is None and not args.force and not any(r.split("/")[0] in roots for r in files):
        sys.exit("This zip does not look like this project (no README.md, web/, core/ ... at its root). "
                 "Use --force if you are sure.")
    plan = build_plan(files, manifest, deletions, int(args.max_file_mb * 1_048_576))
    for rel, why in problems:
        plan["blocked"].append((rel, why))

    show_plan(plan, manifest, args.diff)

    to_write = list(plan["new"]) + list(plan["modified"])
    if args.force:
        to_write += plan["conflict"]
    to_delete = plan["deleted"]
    if not to_write and not to_delete:
        print("\nNothing to apply.")
        return 0
    if args.dry_run:
        print("\nDry run: no files were changed.")
        return 0
    if git_dirty():
        print("\nTip: you have uncommitted changes. Committing first makes the result easy to "
              "review with `git diff`.")
    if not args.yes:
        if not sys.stdin.isatty():
            sys.exit("\nNot interactive: re-run with --yes to apply.")
        if input(f"\nApply {len(to_write)} file(s) and delete {len(to_delete)}? [y/N] ").strip().lower() != "y":
            print("Cancelled. Nothing changed.")
            return 1

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    bdir = ROOT / BACKUP_DIR / stamp
    n = 1
    while bdir.exists() or bdir.with_name(bdir.name + ".undone").exists():
        n += 1
        bdir = ROOT / BACKUP_DIR / f"{stamp}-{n}"
    record = {"created": [], "backed_up": [], "applied_from": zpath.name}

    def backup(rel: str):
        src = ROOT / rel
        dst = bdir / "files" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(src.read_bytes())
        record["backed_up"].append(rel)

    for rel, data in to_write:
        target = ROOT / rel
        if target.is_file():
            backup(rel)
        else:
            record["created"].append(rel)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    for rel in to_delete:
        backup(rel)
        (ROOT / rel).unlink()

    bdir.mkdir(parents=True, exist_ok=True)
    (bdir / "record.json").write_text(json.dumps(record, indent=1), encoding="utf-8")
    print(f"\nApplied: {len(to_write)} written, {len(to_delete)} deleted.")
    print(f"Backup:  {bdir.relative_to(ROOT).as_posix()}/")
    print("Next:    review with `git diff`, or revert with `python tools/share_sync.py undo`.")
    if plan["conflict"] and not args.force:
        print(f"Skipped {len(plan['conflict'])} conflict(s). Merge them by hand, or use --force "
              "to take the zip's version (your local version is backed up).")
    return 0


# ==========================================================================================
# undo
# ==========================================================================================
def cmd_undo(args) -> int:
    root = ROOT / BACKUP_DIR
    runs = sorted(p for p in root.iterdir() if p.is_dir() and ".undone" not in p.name) \
        if root.is_dir() else []
    if not runs:
        print("No applied changes to undo.")
        return 0
    last = runs[-1]
    record = json.loads((last / "record.json").read_text(encoding="utf-8"))
    print(f"Last apply: {last.name} (from {record.get('applied_from', '?')})")
    print(f"  restore {len(record['backed_up'])} file(s), remove {len(record['created'])} new file(s)")
    if not args.yes:
        if not sys.stdin.isatty():
            sys.exit("Not interactive: re-run with --yes to undo.")
        if input("Undo this? [y/N] ").strip().lower() != "y":
            print("Cancelled.")
            return 1
    for rel in record["backed_up"]:
        target = ROOT / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((last / "files" / rel).read_bytes())
    for rel in record["created"]:
        p = ROOT / rel
        if p.is_file():
            p.unlink()
    target = last.with_name(last.name + ".undone")
    n = 1
    while target.exists():
        n += 1
        target = last.with_name(f"{last.name}.undone{n}")
    last.rename(target)
    print("Undone.")
    return 0


# ==========================================================================================
def main() -> int:
    ap = argparse.ArgumentParser(description="Two-way zip sync (pack / apply / undo).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("pack", help="create a clean zip of the project to share")
    p.add_argument("-o", "--output", help="output zip path")
    p.add_argument("--list", action="store_true", help="list files only, do not zip")
    p.add_argument("--max-file-mb", type=float, default=DEFAULT_MAX_FILE_MB)
    p.set_defaults(func=cmd_pack)

    a = sub.add_parser("apply", help="copy files from an updated zip into the project")
    a.add_argument("zip", help="the zip you received back")
    a.add_argument("--dry-run", action="store_true", help="show the plan, change nothing")
    a.add_argument("--yes", action="store_true", help="do not ask for confirmation")
    a.add_argument("--force", action="store_true", help="also overwrite files with conflicts")
    a.add_argument("--diff", action="store_true", help="show text diffs of modified files")
    a.add_argument("--max-file-mb", type=float, default=2.0)
    a.set_defaults(func=cmd_apply)

    u = sub.add_parser("undo", help="revert the last apply")
    u.add_argument("--yes", action="store_true")
    u.set_defaults(func=cmd_undo)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
