"""A picture of a model from every direction, with its measurements (for checking and for listings).

    png = render_collage(mesh, title="Vase Maker  v0.3.0", subtitle="height_mm=80 ...", report=report)

One PNG with an isometric view, the six straight-on views (front, right, back, left, top, bottom)
and a measurements table. The straight-on views share one scale and carry dimension lines for the
overall size; the front and right views also mark the width at the base, the widest point and the
top. Only Pillow and numpy are used: faces are drawn back to front with flat shading, which is
plenty for decorations and keeps the tool light. All text is plain ASCII so any font works.
"""
from __future__ import annotations

import io
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFont

from .estimate import format_duration
from .report import Report

SS = 2  # supersampling: draw at 2x and shrink for smooth edges
WIDTH, HEIGHT = 2800, 1850
MARGIN = 40
HEADER_H = 170
CELL_W, CELL_H = 650, 780

# colours
PAGE = (238, 242, 244)
CELL = (251, 252, 253)
BORDER = (203, 213, 218)
INK = (23, 35, 45)
SOFT = (82, 99, 111)
PEN = (29, 95, 208)
DIM = (66, 82, 94)
OK, WARN, BAD = (27, 122, 75), (154, 91, 0), (179, 38, 30)
MODEL = (150, 176, 208)

# Padding inside a straight-on cell: room for the height dimension (left) and, on the views that
# mark the base / widest / top widths, their labels (right). Other views are padded evenly so the
# model sits in the middle of its cell.
PAD_L, PAD_T, PAD_B = 125, 70, 100
PAD_R_MARKED, PAD_R_PLAIN = 195, 125
MARKED_VIEWS = {"front": "x", "right": "y"}  # view -> the model axis its width markers measure


def _pad_right(view_key: str) -> int:
    return PAD_R_MARKED if view_key in MARKED_VIEWS else PAD_R_PLAIN


@dataclass(frozen=True)
class View:
    name: str
    right: tuple[float, float, float]
    up: tuple[float, float, float]
    forward: tuple[float, float, float]  # the direction the camera looks


# right x up = -forward for every view, so Z stays up and mirror images are avoided.
VIEWS = {
    "front": View("FRONT", (1, 0, 0), (0, 0, 1), (0, 1, 0)),
    "right": View("RIGHT", (0, 1, 0), (0, 0, 1), (-1, 0, 0)),
    "back": View("BACK", (-1, 0, 0), (0, 0, 1), (0, -1, 0)),
    "left": View("LEFT", (0, -1, 0), (0, 0, 1), (1, 0, 0)),
    "top": View("TOP", (1, 0, 0), (0, 1, 0), (0, 0, -1)),
    "bottom": View("BOTTOM", (-1, 0, 0), (0, 1, 0), (0, 0, 1)),
}


def _iso_view() -> View:
    forward = np.array([-1.0, 1.15, -0.85])
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, (0, 0, 1))
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    return View("ISOMETRIC", tuple(right), tuple(up), tuple(forward))


ISO = _iso_view()


# --------------------------------------------------------------------------------------
# Drawing helpers (positions are in final pixels; the canvas scales them by SS)
# --------------------------------------------------------------------------------------

@lru_cache(maxsize=None)
def _font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.load_default(size=size)


class _Canvas:
    def __init__(self, width: int, height: int, background):
        self.size = (width, height)
        self.img = Image.new("RGB", (width * SS, height * SS), background)
        self.draw = ImageDraw.Draw(self.img)

    def _s(self, points):
        return [(x * SS, y * SS) for x, y in points]

    def line(self, p0, p1, color, width=2.0):
        self.draw.line(self._s([p0, p1]), fill=color, width=max(1, round(width * SS)))

    def dashed(self, p0, p1, color, width=2.0, dash=14, gap=9):
        (x0, y0), (x1, y1) = p0, p1
        length = float(np.hypot(x1 - x0, y1 - y0))
        if length == 0:
            return
        ux, uy = (x1 - x0) / length, (y1 - y0) / length
        pos = 0.0
        while pos < length:
            end = min(pos + dash, length)
            self.line((x0 + ux * pos, y0 + uy * pos), (x0 + ux * end, y0 + uy * end), color, width)
            pos += dash + gap

    def rect(self, box, fill, outline=None, radius=0, width=2):
        x0, y0, x1, y1 = box
        self.draw.rounded_rectangle(
            [x0 * SS, y0 * SS, x1 * SS, y1 * SS], radius=radius * SS, fill=fill, outline=outline, width=width * SS
        )

    def polygon(self, points, fill):
        self.draw.polygon(points, fill=fill)

    def text(self, xy, string, size, fill=INK, anchor="la", halo=None):
        font = _font(size * SS)
        x, y = xy[0] * SS, xy[1] * SS
        if halo is not None:
            l, t, r, b = self.draw.textbbox((x, y), string, font=font, anchor=anchor)
            pad = 5 * SS
            self.draw.rectangle([l - pad, t - pad, r + pad, b + pad], fill=halo)
        self.draw.text((x, y), string, font=font, fill=fill, anchor=anchor)

    def text_width(self, string, size) -> float:
        return _font(size * SS).getlength(string) / SS

    def arrow_head(self, tip, direction, color, size=14):
        dx, dy = direction
        norm = float(np.hypot(dx, dy)) or 1.0
        dx, dy = dx / norm, dy / norm
        base = (tip[0] - dx * size, tip[1] - dy * size)
        nx, ny = -dy * size * 0.35, dx * size * 0.35
        self.draw.polygon(self._s([tip, (base[0] + nx, base[1] + ny), (base[0] - nx, base[1] - ny)]), fill=color)

    def dim_line(self, p0, p1, color=DIM, width=2.0):
        """A line with an arrow head at both ends."""
        self.line(p0, p1, color, width)
        self.arrow_head(p0, (p0[0] - p1[0], p0[1] - p1[1]), color)
        self.arrow_head(p1, (p1[0] - p0[0], p1[1] - p0[1]), color)

    def result(self) -> Image.Image:
        return self.img.resize(self.size, Image.LANCZOS)


# --------------------------------------------------------------------------------------
# Geometry
# --------------------------------------------------------------------------------------

def _project(points: np.ndarray, view: View) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Screen u (right), v (up) and depth (larger = farther) of 3D points."""
    return points @ np.array(view.right), points @ np.array(view.up), points @ np.array(view.forward)


def _extent(mesh: trimesh.Trimesh, view: View) -> tuple[float, float, float, float]:
    u, v, _ = _project(mesh.vertices, view)
    return float(u.min()), float(u.max()), float(v.min()), float(v.max())


@dataclass
class _Fit:
    """Maps view coordinates (mm) to pixels: scale and the pixel of (u_min, v_max)."""
    scale: float
    x0: float
    y0: float
    u_min: float
    v_max: float

    def px(self, u, v):
        return self.x0 + (u - self.u_min) * self.scale, self.y0 + (self.v_max - v) * self.scale


def _fit(extent, box, scale=None) -> _Fit:
    """Centre a view extent in a pixel box (left, top, right, bottom); scale is chosen to fit unless given."""
    u0, u1, v0, v1 = extent
    left, top, right, bottom = box
    eu, ev = max(u1 - u0, 1e-6), max(v1 - v0, 1e-6)
    if scale is None:
        scale = min((right - left) / eu, (bottom - top) / ev)
    x0 = left + ((right - left) - eu * scale) / 2
    y0 = top + ((bottom - top) - ev * scale) / 2
    return _Fit(scale, x0, y0, u0, v1)


def _draw_model(canvas: _Canvas, mesh: trimesh.Trimesh, view: View, fit: _Fit) -> None:
    """Flat-shaded faces, farthest first. Faces turned away from the camera are skipped."""
    forward = np.array(view.forward)
    right, up = np.array(view.right), np.array(view.up)
    normals = mesh.face_normals
    visible = np.nonzero(normals @ forward < -1e-9)[0]
    if visible.size == 0:
        return
    tri = mesh.triangles[visible]
    centre_depth = (tri.mean(axis=1)) @ forward
    order = np.argsort(-centre_depth)  # farthest first
    visible, tri = visible[order], tri[order]

    light = -forward * 0.7 + up * 0.55 - right * 0.35
    light /= np.linalg.norm(light)
    shade = np.clip(normals[visible] @ light, 0.0, 1.0)
    colours = (np.array(MODEL)[None, :] * (0.34 + 0.66 * shade[:, None])).astype(np.uint8)

    u = tri @ right
    v = tri @ up
    x = (fit.x0 + (u - fit.u_min) * fit.scale) * SS
    y = (fit.y0 + (fit.v_max - v) * fit.scale) * SS
    coords = np.stack([x, y], axis=-1).tolist()
    for poly, colour in zip(coords, map(tuple, colours.tolist())):
        canvas.polygon(poly, colour)


def _section_levels(mesh: trimesh.Trimesh) -> list[dict]:
    """Width of the model at its base, widest point and top (X and Y ranges at a few heights)."""
    z0, z1 = float(mesh.bounds[0][2]), float(mesh.bounds[1][2])
    height = z1 - z0
    if height < 2.0:
        return []
    edge = max(0.5, 0.01 * height)
    rows = []
    for z in np.linspace(z0 + edge, z1 - edge, 41):
        seg = trimesh.intersections.mesh_plane(mesh, [0, 0, 1], [0, 0, z])
        if len(seg) == 0:
            continue
        pts = seg.reshape(-1, 3)
        rows.append({"z": float(z), "x": (float(pts[:, 0].min()), float(pts[:, 0].max())),
                     "y": (float(pts[:, 1].min()), float(pts[:, 1].max()))})
    if not rows:
        return []
    widest = max(rows, key=lambda r: max(r["x"][1] - r["x"][0], r["y"][1] - r["y"][0]))
    levels = [{"name": "base", **rows[0]}, {"name": "widest", **widest}, {"name": "top", **rows[-1]}]
    return levels


def _distinct(levels: list[dict], axis: str) -> list[dict]:
    """Drop levels whose width matches one already kept (a cylinder keeps a single 'width')."""
    kept: list[dict] = []
    for level in levels:
        width = level[axis][1] - level[axis][0]
        if all(abs(width - (k[axis][1] - k[axis][0])) >= 0.3 for k in kept):
            kept.append(level)
    if len(kept) == 1:
        kept[0] = {**kept[0], "name": "width"}
    return kept


# --------------------------------------------------------------------------------------
# Cells
# --------------------------------------------------------------------------------------

def _cell(canvas: _Canvas, box, label: str) -> None:
    x, y, w, h = box
    canvas.rect((x, y, x + w, y + h), CELL, BORDER, radius=10)
    canvas.text((x + 22, y + 16), label, 26, SOFT)


def _ortho_cell(canvas, mesh, key, box, scale, levels) -> None:
    view = VIEWS[key]
    x, y, w, h = box
    _cell(canvas, box, view.name)
    extent = _extent(mesh, view)
    fit = _fit(extent, (x + PAD_L, y + PAD_T, x + w - _pad_right(key), y + h - PAD_B), scale)
    _draw_model(canvas, mesh, view, fit)

    u0, u1, v0, v1 = extent
    left, top = fit.px(u0, v1)
    right, bottom = fit.px(u1, v0)

    # overall width (below) and height (left)
    gap = 44
    canvas.line((left, bottom + 4), (left, bottom + gap + 8), SOFT, 1.5)
    canvas.line((right, bottom + 4), (right, bottom + gap + 8), SOFT, 1.5)
    canvas.dim_line((left, bottom + gap), (right, bottom + gap))
    canvas.text(((left + right) / 2, bottom + gap + 14), f"{u1 - u0:.1f} mm", 28, INK, anchor="ma")

    canvas.line((left - 4, top), (left - gap - 8, top), SOFT, 1.5)
    canvas.line((left - 4, bottom), (left - gap - 8, bottom), SOFT, 1.5)
    canvas.dim_line((left - gap, top), (left - gap, bottom))
    canvas.text((left - gap, (top + bottom) / 2), f"{v1 - v0:.1f} mm", 28, INK, anchor="mm", halo=CELL)

    # width at base / widest / top, marked on the front and right views
    axis = MARKED_VIEWS.get(key)
    if axis and levels:
        label_x = right + 34
        last_y = -1e9
        for level in sorted(_distinct(levels, axis), key=lambda l: -l["z"]):
            a, b = level[axis]
            ly = fit.y0 + (fit.v_max - level["z"]) * fit.scale
            xa, _ = fit.px(a, 0)
            xb, _ = fit.px(b, 0)
            canvas.dashed((xa, ly), (xb, ly), PEN, 2.0)
            canvas.dashed((xb, ly), (label_x - 8, ly), PEN, 1.2, dash=6, gap=6)
            ty = max(ly, last_y + 34)
            last_y = ty
            canvas.text((label_x, ty), f"{level['name']} {b - a:.1f}", 25, PEN, anchor="lm")


def _wrap(canvas: _Canvas, text: str, size: int, width: float, max_lines: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if canvas.text_width(trial, size) <= width:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip() + " ..."
    return lines


def _table(canvas: _Canvas, x, y, w, h, rows, issues) -> None:
    canvas.text((x, y), "MEASUREMENTS", 26, SOFT)
    row_y = y + 52
    for label, value, colour in rows:
        canvas.text((x, row_y), label, 28, SOFT)
        canvas.text((x + w, row_y), value, 30, colour, anchor="ra")
        canvas.line((x, row_y + 46), (x + w, row_y + 46), BORDER, 1.5)
        row_y += 60
    row_y += 10
    for issue in issues[:3]:
        colour = BAD if issue.severity == "error" else WARN
        tag = "Error: " if issue.severity == "error" else "Warning: "
        for i, line in enumerate(_wrap(canvas, tag + issue.message, 22, w, 3)):
            canvas.text((x, row_y), line, 22, colour)
            row_y += 28
        row_y += 8


def _fmt(value, template: str) -> str:
    return "n/a" if value is None else template.format(value)


# --------------------------------------------------------------------------------------
# Public
# --------------------------------------------------------------------------------------

def render_collage(
    mesh: trimesh.Trimesh,
    *,
    title: str,
    subtitle: str = "",
    report: Report | None = None,
    facts: list[tuple[str, str]] | None = None,
) -> bytes:
    """Return PNG bytes. `facts` are extra (label, value) rows for the measurements table."""
    canvas = _Canvas(WIDTH, HEIGHT, PAGE)

    # header
    canvas.text((MARGIN, 34), title, 62, INK)
    canvas.text((WIDTH - MARGIN, 40), "Parametric Generator", 26, SOFT, anchor="ra")
    if report is not None:
        colour = OK if not report.issues else (BAD if report.errors else WARN)
        canvas.text((WIDTH - MARGIN, 80), f"Checks: {report.summary()}", 30, colour, anchor="ra")
    for i, line in enumerate(_wrap(canvas, subtitle, 24, WIDTH - 2 * MARGIN - 420, 2)):
        canvas.text((MARGIN, 116 + i * 30), line, 24, SOFT)

    # grid of cells
    def cell_box(col, row, span=1):
        return (MARGIN + col * (CELL_W + MARGIN), HEADER_H + MARGIN + row * (CELL_H + MARGIN),
                CELL_W * span + MARGIN * (span - 1), CELL_H)

    layout = {"front": (2, 0), "right": (3, 0), "back": (0, 1), "left": (1, 1), "top": (2, 1), "bottom": (3, 1)}

    # one scale for all straight-on views, so sizes can be compared between them
    scale = min(
        min(
            (CELL_W - PAD_L - _pad_right(key)) / max(e[1] - e[0], 1e-6),
            (CELL_H - PAD_T - PAD_B) / max(e[3] - e[2], 1e-6),
        )
        for key, e in ((k, _extent(mesh, v)) for k, v in VIEWS.items())
    )
    levels = _section_levels(mesh)
    for key, (col, row) in layout.items():
        _ortho_cell(canvas, mesh, key, cell_box(col, row), scale, levels)

    # isometric view with the measurements table beside it
    ix, iy, iw, ih = cell_box(0, 0, span=2)
    _cell(canvas, (ix, iy, iw, ih), ISO.name)
    table_w = 500
    rows: list[tuple[str, str, tuple]] = []
    m = report.measurements if report else {}
    size = mesh.bounds[1] - mesh.bounds[0]
    rows.append(("Size W x D x H", f"{size[0]:.1f} x {size[1]:.1f} x {size[2]:.1f} mm", INK))
    rows.append(("Volume", _fmt(m.get("volume_cm3"), "{:.1f} cm3") if report else f"{mesh.volume / 1000:.1f} cm3", INK))
    if report:
        rows.append(("Thinnest wall", _fmt(m.get("min_wall_mm"), "{:.2f} mm"), INK))
        rows.append(("Base contact", _fmt(m.get("bed_contact_mm2"), "{:.0f} mm2"), INK))
    rows.append(("Triangles", f"{len(mesh.faces):,}", INK))
    est = report.estimate if report else None
    if est:
        rows.append(("Filament (est.)", f"{est['weight_g']:g} g, {est['filament_m']:g} m", INK))
        rows.append(("Print time (est.)", format_duration(est["time_min"]), INK))
        if est["cost"] is not None:
            rows.append(("Material cost (est.)", f"{est['cost']:g} {est['currency']}", INK))
    for label, value in facts or []:
        rows.append((label, value, INK))
    _table(canvas, ix + 30, iy + 80, table_w, ih - 100, rows, report.issues if report else [])

    area = (ix + table_w + 80, iy + 60, ix + iw - 30, iy + ih - 40)
    fit = _fit(_extent(mesh, ISO), area)
    _draw_model(canvas, mesh, ISO, fit)

    out = io.BytesIO()
    canvas.result().save(out, format="PNG", optimize=True)
    return out.getvalue()


THUMB_W, THUMB_H = 320, 400
THUMB_PAD = 26


def render_thumbnail(mesh: trimesh.Trimesh, width: int = THUMB_W, height: int = THUMB_H) -> bytes:
    """PNG bytes: the model in the isometric view on a plain card, no text (the preset picker and the gallery)."""
    canvas = _Canvas(width, height, CELL)
    area = (THUMB_PAD, THUMB_PAD, width - THUMB_PAD, height - THUMB_PAD)
    _draw_model(canvas, mesh, ISO, _fit(_extent(mesh, ISO), area))
    out = io.BytesIO()
    canvas.result().save(out, format="PNG", optimize=True)
    return out.getvalue()


def summarize_params(values: dict, skip: tuple[str, ...] = ("segments", "rings")) -> str:
    """'profile=bulb height_mm=80 ...' for the subtitle of the collage."""
    parts = []
    for key, value in values.items():
        if key in skip:
            continue
        if isinstance(value, list) and value and isinstance(value[0], dict):
            parts.append(f"{key}=[{len(value)} parts]")  # one entry per part: too long for a subtitle
        else:
            parts.append(f"{key}={value:g}" if isinstance(value, float) else f"{key}={value}")
    return "  ".join(parts)
