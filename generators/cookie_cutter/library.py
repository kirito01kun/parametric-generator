"""The shape library: `shapes/library.csv` (one row per shape) and one SVG per row in `shapes/<category>/<id>.svg`.

    LIBRARY.entries()          # list of dicts for the app: id, name, category, tags
    LIBRARY.image_path(id)     # the SVG, as a picture of the cookie
    outline(id, size_mm)       # the cookie outline as a shapely polygon, scaled and centred, ready for geometry.py

Only the geometry of the paths is used (colours and strokes are ignored). A shape is one closed outline without holes
(holes would leave free-standing rings; see the README). The SVG shows the cookie as you will see it on the dough, so the
printed cutter is its mirror image (a cutter is pressed in upside down): the outline is used with its SVG coordinates as they are.
"""
from __future__ import annotations

import csv
import functools
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from shapely import affinity
from shapely.geometry import Polygon

SHAPES_DIR = Path(__file__).resolve().parent / "shapes"
CSV_PATH = SHAPES_DIR / "library.csv"
CSV_FIELDS = ("id", "name", "category", "tags", "source", "author", "license", "added", "notes")
_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")


class LibraryError(ValueError):
    """The library files are inconsistent (the message lists every problem)."""


@dataclass(frozen=True)
class Entry:
    id: str
    name: str
    category: str
    tags: tuple[str, ...]
    source: str
    author: str
    license: str
    added: str
    notes: str

    @property
    def path(self) -> Path:
        return SHAPES_DIR / self.category / f"{self.id}.svg"

    def public(self) -> dict:
        return {"id": self.id, "name": self.name, "category": self.category, "tags": list(self.tags)}


def read_rows(csv_path: Path = CSV_PATH, shapes_dir: Path = SHAPES_DIR) -> tuple[list[Entry], list[str]]:
    """(entries, problems). Problems are everything that makes the library inconsistent."""
    problems: list[str] = []
    entries: list[Entry] = []
    if not csv_path.is_file():
        return [], [f"{csv_path} is missing"]
    with csv_path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = [f for f in CSV_FIELDS if f not in (reader.fieldnames or [])]
        if missing:
            return [], [f"library.csv has no column(s): {', '.join(missing)}"]
        seen: set[str] = set()
        for number, row in enumerate(reader, start=2):
            sid = (row["id"] or "").strip()
            if not _ID.match(sid):
                problems.append(f"row {number}: id '{sid}' must be lowercase letters, digits and hyphens")
                continue
            if sid in seen:
                problems.append(f"row {number}: id '{sid}' appears twice")
            seen.add(sid)
            for needed in ("name", "category", "source", "author", "license"):
                if not (row[needed] or "").strip():
                    problems.append(f"{sid}: '{needed}' is empty (provenance is required for every shape)")
            entry = Entry(
                id=sid, name=row["name"].strip(), category=row["category"].strip(),
                tags=tuple(t.strip() for t in (row["tags"] or "").split(";") if t.strip()),
                source=row["source"].strip(), author=row["author"].strip(), license=row["license"].strip(),
                added=row["added"].strip(), notes=row["notes"].strip(),
            )
            if not (shapes_dir / entry.category / f"{sid}.svg").is_file():
                problems.append(f"{sid}: no file shapes/{entry.category}/{sid}.svg")
            entries.append(entry)
    listed = {(e.category, e.id) for e in entries}
    for svg in sorted(shapes_dir.glob("*/*.svg")):
        if (svg.parent.name, svg.stem) not in listed:
            problems.append(f"{svg.relative_to(shapes_dir).as_posix()} has no row in library.csv")
    return entries, problems


@functools.lru_cache(maxsize=1)
def _load() -> dict[str, Entry]:
    entries, problems = read_rows()
    if problems:
        raise LibraryError("The shape library is inconsistent:\n  " + "\n  ".join(problems))
    return {e.id: e for e in entries}


class Library:
    """What the registry, the API and the web app need from a generator's library."""

    def ids(self) -> list[str]:
        return list(_load())

    def entries(self) -> list[dict]:
        return [e.public() for e in _load().values()]

    def entry(self, shape_id: str) -> Entry:
        try:
            return _load()[shape_id]
        except KeyError:
            raise KeyError(f"Unknown shape '{shape_id}'") from None

    def image_path(self, shape_id: str) -> Path:
        return self.entry(shape_id).path


LIBRARY = Library()


# --------------------------------------------------------------------------------------
# Reading an outline
# --------------------------------------------------------------------------------------

def read_svg_outline(path: Path, points_per_extent: int = 500) -> Polygon:
    """The outline in an SVG file as one polygon, in the file's own units and orientation (y as in the file).

    Curves are flattened to about 1/500 of the drawing's size. Several closed paths are combined by even-odd, so a path inside
    another one becomes a hole (which `outline_problems` then reports). Open paths are closed.
    """
    from svgelements import SVG, Path as SvgPath, Shape

    rings: list[np.ndarray] = []
    for element in SVG.parse(str(path)).elements():
        if not isinstance(element, Shape):
            continue
        svg_path = SvgPath(element)
        svg_path.reify()
        for sub in svg_path.as_subpaths():
            piece = SvgPath(sub)
            bbox = piece.bbox()
            if bbox is None or piece.length() == 0:
                continue
            extent = max(bbox[2] - bbox[0], bbox[3] - bbox[1])
            count = int(min(4000, max(48, piece.length() / (extent / points_per_extent))))
            pts = np.array(piece.npoint(np.linspace(0, 1, count, endpoint=False)), dtype=float)
            rings.append(pts)
    if not rings:
        raise LibraryError(f"{path.name}: no closed path found")
    polygon = Polygon(rings[0]).buffer(0)
    for ring in rings[1:]:
        polygon = polygon.symmetric_difference(Polygon(ring).buffer(0))
    return polygon


def outline_problems(polygon, size_mm: float = 50.0) -> list[str]:
    """Reasons a shape cannot become a good cutter at `size_mm` (empty list: fine). Used by the tests and when adding shapes."""
    if polygon.is_empty:
        return ["the outline is empty"]
    if polygon.geom_type != "Polygon":
        return [f"the outline is {polygon.geom_type} (separate pieces): a cutter must be one connected outline"]
    problems: list[str] = []
    if not polygon.is_valid:
        return ["the outline crosses itself"]  # nothing else can be measured on a broken outline
    if len(polygon.interiors):
        problems.append(f"the outline has {len(polygon.interiors)} hole(s): free-standing rings are not supported yet")
    x0, y0, x1, y1 = polygon.bounds
    long_side, short_side = max(x1 - x0, y1 - y0), min(x1 - x0, y1 - y0)
    if short_side <= 0 or long_side / short_side > 5:
        problems.append("the shape is more than 5 times longer than wide")
    # Narrow necks: the cookie would break and the dough would not release. Shapes thinner than 3 mm at this size vanish when the
    # outline is shrunk by 1.5 mm and grown back. Points and corners also vanish, so only a large lost share is a problem.
    k = size_mm / long_side
    r = 1.5 / k
    opened = polygon.buffer(-r).buffer(r)
    lost = polygon.difference(opened).area / polygon.area
    if lost > 0.06:
        problems.append(f"{lost:.0%} of the shape is thinner than 3 mm at {size_mm:g} mm (narrow arms or necks)")
    # a thin neck that would snap, even if it is a small part of the area: shrinking and growing the outline back splits it in two
    pieces = [g for g in getattr(opened, "geoms", [opened]) if g.area > 0.02 * polygon.area]
    if len(pieces) > 1:
        problems.append(f"a neck thinner than 3 mm at {size_mm:g} mm joins two parts of the shape, and would break")
    return problems


def normalize(polygon: Polygon, size_mm: float) -> Polygon:
    """Scale so the longest side is `size_mm`, put the long side along X (a quarter turn if needed) and centre on the origin."""
    x0, y0, x1, y1 = polygon.bounds
    k = size_mm / max(x1 - x0, y1 - y0)
    out = affinity.scale(polygon, k, k, origin=(0, 0))
    x0, y0, x1, y1 = out.bounds
    if (y1 - y0) > (x1 - x0):
        out = affinity.rotate(out, 90, origin=(0, 0))
        x0, y0, x1, y1 = out.bounds
    return affinity.translate(out, -(x0 + x1) / 2, -(y0 + y1) / 2)


@functools.lru_cache(maxsize=256)
def _raw(shape_id: str) -> Polygon:
    return read_svg_outline(LIBRARY.image_path(shape_id))


def outline(shape_id: str, size_mm: float) -> Polygon:
    """The cookie outline of a library shape, `size_mm` long, centred, long side along X."""
    return normalize(_raw(shape_id), size_mm)
