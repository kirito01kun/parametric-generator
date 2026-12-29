"""Creates the formula-made shapes of the library: one SVG per shape and their rows in `shapes/library.csv`.

    python generators/cookie_cutter/make_formula_shapes.py

Every shape here is built from circles, ellipses, polygons and curves (so it is original work with no outside source). The script owns the
rows whose `source` starts with "formula:" and rewrites them each time; rows from other sources (your own drawings, traced shapes...) are kept
untouched. To add a shape: write a builder below, add one line to SHAPES, run the script, look at the picture, run the tests.
Pictures are drawn upright; the cutter is their mirror image on purpose (see library.py).
"""
from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1])]

from shapely import affinity  # noqa: E402
from shapely.geometry import Point, Polygon, box  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

from generators.cookie_cutter.library import CSV_FIELDS, CSV_PATH, SHAPES_DIR  # noqa: E402

ADDED = "2026-12-24"
RES = 48  # segments per quarter circle: smooth outlines


# ---- building blocks (y points up; units are arbitrary, shapes are scaled afterwards) -------------------------------------------------
def circle(x, y, r):
    return Point(x, y).buffer(r, quad_segs=RES)


def ellipse(x, y, rx, ry, deg=0.0):
    e = affinity.scale(Point(0, 0).buffer(1, quad_segs=RES), rx, ry)
    return affinity.translate(affinity.rotate(e, deg, origin=(0, 0)), x, y)


def rrect(x, y, w, h, r=0.0, deg=0.0):
    b = box(-w / 2, -h / 2, w / 2, h / 2)
    r = min(r, min(w, h) / 2 - 0.01)  # a radius of half the width or more would shrink the box to nothing
    if r > 0:
        b = b.buffer(-r, quad_segs=RES).buffer(r, quad_segs=RES)
    return affinity.translate(affinity.rotate(b, deg, origin=(0, 0)), x, y)


def smooth(shape, r):
    """Round the convex corners."""
    return shape.buffer(-r, quad_segs=RES).buffer(r, quad_segs=RES)


def fillet(shape, r):
    """Round the concave corners."""
    return shape.buffer(r, quad_segs=RES).buffer(-r, quad_segs=RES)


def regular(n, r, start=90):
    return Polygon([(r * math.cos(math.radians(start + 360 * i / n)), r * math.sin(math.radians(start + 360 * i / n))) for i in range(n)])


def star(n, ro, ri):
    pts = []
    for i in range(2 * n):
        a = math.radians(90 + 180 * i / n)
        r = ro if i % 2 == 0 else ri
        pts.append((r * math.cos(a), r * math.sin(a)))
    return Polygon(pts)


def curve(fn, n=720):
    return Polygon([fn(2 * math.pi * i / n) for i in range(n)])


def heart(width=1.0):
    return curve(lambda t: (width * 16 * math.sin(t) ** 3, 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)))


def petals(n, centre_r, reach, width, deg0=90):
    parts = [circle(0, 0, centre_r)]
    for i in range(n):
        a = deg0 + 360 * i / n
        parts.append(affinity.rotate(ellipse(reach, 0, width[0], width[1]), a, origin=(0, 0)))
    return fillet(unary_union(parts), 1.5)


def scalloped(n, core, bump):
    return unary_union([circle(0, 0, core)] + [circle(core * math.cos(2 * math.pi * i / n), core * math.sin(2 * math.pi * i / n), bump) for i in range(n)])


def mirror_x(shape):
    return affinity.scale(shape, -1, 1, origin=(0, 0))


# ---- shapes ----------------------------------------------------------------------------------------------------------------------------
def egg():
    return curve(lambda t: (36 * math.cos(t) * (1 - 0.16 * math.sin(t)), 50 * math.sin(t)))


def teardrop():
    return smooth(unary_union([circle(0, -16, 32), Point(0, 52)]).convex_hull, 1.5)


def crescent():
    return smooth(circle(0, 0, 50).difference(circle(20, 0, 40)), 1.2)


def sun():
    rays = [affinity.rotate(Polygon([(-7, 26), (7, 26), (0, 50)]), 360 * i / 12, origin=(0, 0)) for i in range(12)]
    return unary_union([circle(0, 0, 30)] + rays)


def leaf():
    lens = circle(-22, 0, 48).intersection(circle(22, 0, 48))
    return affinity.rotate(smooth(lens, 1.5), 45, origin=(0, 0))


def cloud():
    return fillet(unary_union([circle(-26, -4, 22), circle(2, 8, 27), circle(28, -4, 21), rrect(0, -14, 78, 24, 12)]), 2)


def mushroom():
    cap = circle(0, 2, 44).intersection(box(-50, 2, 50, 60))
    return fillet(unary_union([cap, rrect(0, -22, 28, 48, 8)]), 3)


def christmas_tree():
    tiers = [Polygon([(0, 52), (-24, 22), (24, 22)]), Polygon([(0, 34), (-33, -2), (33, -2)]), Polygon([(0, 14), (-42, -28), (42, -28)])]
    return smooth(unary_union(tiers + [rrect(0, -36, 14, 20, 1)]), 1.5)


def cat():
    head = ellipse(0, -4, 40, 34)
    ears = [Polygon([(-38, 8), (-35, 52), (-6, 28)]), Polygon([(38, 8), (35, 52), (6, 28)])]
    return smooth(unary_union([head] + ears), 1.5)


def bear():
    return unary_union([circle(0, -4, 36), circle(-29, 30, 14), circle(29, 30, 14)])


def bunny():
    return fillet(unary_union([circle(0, -16, 30), ellipse(-13, 26, 9.5, 27, 8), ellipse(13, 26, 9.5, 27, -8)]), 2)


def fish():
    return fillet(unary_union([ellipse(-8, 0, 38, 24), Polygon([(22, 0), (50, 24), (50, -24)])]), 2.5)


def bone():
    ends = [circle(sx * 36, sy * 10, 11) for sx in (-1, 1) for sy in (-1, 1)]
    return fillet(unary_union([rrect(0, 0, 70, 20, 4)] + ends), 3)


def turtle():
    feet = [circle(sx * 24, sy * 22, 10) for sx in (-1, 1) for sy in (-1, 1)]
    return fillet(unary_union([ellipse(0, 0, 36, 28)] + feet + [circle(0, 38, 11), Polygon([(-5, -26), (5, -26), (0, -44)])]), 2)


def gingerbread():
    parts = [
        circle(0, 36, 15),
        rrect(0, 8, 32, 46, 9),
        rrect(-27, 14, 38, 13, 6.4, 24),
        rrect(27, 14, 38, 13, 6.4, -24),
        rrect(-13, -26, 15, 46, 7.3, -9),
        rrect(13, -26, 15, 46, 7.3, 9),
    ]
    return fillet(unary_union(parts), 3.5)


def pumpkin():
    lobes = [ellipse(x, 0, rx, 34) for x, rx in ((-30, 14), (-16, 20), (0, 22), (16, 20), (30, 14))]
    return fillet(unary_union(lobes + [rrect(2, 40, 9, 12, 2.5, -8)]), 2)


def ghost():
    body = [circle(0, 8, 32), box(-32, -30, 32, 8)]
    skirt = [circle(x, -30, 10.67) for x in (-21.33, 0, 21.33)]
    return fillet(unary_union(body + skirt), 2)


def snowman():
    return fillet(unary_union([circle(0, -30, 25), circle(0, 8, 18.5), circle(0, 36, 13)]), 2)


def bell():
    flare = Polygon([(-15, 30), (15, 30), (36, -18), (-36, -18)])
    return fillet(unary_union([flare, circle(0, 31, 16), rrect(0, -18, 78, 8, 4), circle(0, -26, 8)]), 3)


def stocking():
    return fillet(unary_union([rrect(-8, 14, 28, 66, 7), rrect(4, -26, 54, 26, 12), rrect(-8, 42, 36, 12, 4)]), 3)


def house():
    return smooth(Polygon([(-36, -36), (36, -36), (36, 8), (0, 46), (-36, 8)]), 2.5)


def crown():
    return smooth(Polygon([(-44, -28), (44, -28), (48, 26), (25, 5), (0, 34), (-25, 5), (-48, 26)]), 1.5)


def lightning():
    return smooth(Polygon([(10, 50), (-26, -4), (-4, -4), (-12, -50), (28, 8), (4, 8)]), 1)


def speech_bubble():
    return fillet(unary_union([rrect(0, 8, 90, 62, 18), Polygon([(-24, -16), (-32, -48), (10, -16)])]), 3)


def arch():
    return smooth(unary_union([box(-32, -46, 32, 14), circle(0, 14, 32)]), 1.5)


# id, name, category, tags, builder
SHAPES = [
    ("circle", "Circle", "shapes", "round;basic", lambda: circle(0, 0, 50)),
    ("oval", "Oval", "shapes", "round;ellipse;basic", lambda: ellipse(0, 0, 50, 36)),
    ("egg", "Egg", "shapes", "easter;round", egg),
    ("teardrop", "Teardrop", "shapes", "drop;water", teardrop),
    ("square", "Square", "shapes", "basic;square", lambda: smooth(box(-42, -42, 42, 42), 3)),
    ("rounded-square", "Rounded square", "shapes", "basic;square", lambda: rrect(0, 0, 84, 84, 18)),
    ("rectangle", "Rectangle", "shapes", "basic;bar", lambda: smooth(box(-48, -30, 48, 30), 3)),
    ("rounded-rectangle", "Rounded rectangle", "shapes", "basic;bar", lambda: rrect(0, 0, 96, 62, 18)),
    ("triangle", "Triangle", "shapes", "basic;triangle", lambda: smooth(regular(3, 52), 4)),
    ("diamond", "Diamond", "shapes", "basic;rhombus", lambda: smooth(Polygon([(0, 52), (34, 0), (0, -52), (-34, 0)]), 3)),
    ("pentagon", "Pentagon", "shapes", "basic;polygon", lambda: smooth(regular(5, 50), 3)),
    ("hexagon", "Hexagon", "shapes", "basic;polygon", lambda: smooth(regular(6, 50, 0), 3)),
    ("octagon", "Octagon", "shapes", "basic;polygon;stop", lambda: smooth(regular(8, 50, 22.5), 2.5)),
    ("scalloped-circle-8", "Scalloped circle, 8", "shapes", "scalloped;round;lace", lambda: scalloped(8, 37, 15.5)),
    ("scalloped-circle-12", "Scalloped circle, 12", "shapes", "scalloped;round;lace", lambda: scalloped(12, 40, 10.5)),
    ("arch", "Arch", "shapes", "arch;door;window", arch),
    ("crescent", "Crescent moon", "shapes", "moon;night", crescent),
    ("star-4", "Star, 4 points", "stars-hearts", "star;sparkle", lambda: smooth(star(4, 52, 20), 1.2)),
    ("star-5", "Star, 5 points", "stars-hearts", "star;classic", lambda: smooth(star(5, 52, 22), 1.2)),
    ("star-5-chubby", "Chubby star", "stars-hearts", "star;soft", lambda: smooth(star(5, 52, 30), 5)),
    ("star-6", "Star, 6 points", "stars-hearts", "star;snow", lambda: smooth(star(6, 52, 28), 1.2)),
    ("star-8", "Star, 8 points", "stars-hearts", "star;compass", lambda: smooth(star(8, 52, 34), 1.2)),
    ("sunburst", "Sunburst", "stars-hearts", "sun;star;badge", lambda: smooth(star(14, 52, 42), 1)),
    ("heart", "Heart", "stars-hearts", "heart;love;valentine", lambda: heart(1.0)),
    ("heart-fat", "Plump heart", "stars-hearts", "heart;love;valentine", lambda: heart(1.18)),
    ("heart-slim", "Slim heart", "stars-hearts", "heart;love;valentine", lambda: heart(0.82)),
    ("flower-5", "Flower, 5 petals", "flowers-nature", "flower;spring", lambda: petals(5, 17, 25, (23, 17))),
    ("flower-6", "Flower, 6 petals", "flowers-nature", "flower;spring", lambda: petals(6, 17, 26, (21, 14))),
    ("flower-8", "Flower, 8 petals", "flowers-nature", "flower;spring", lambda: petals(8, 18, 28, (18, 11))),
    ("flower-12", "Daisy", "flowers-nature", "flower;daisy;spring", lambda: petals(12, 20, 30, (16, 7.5))),
    ("leaf", "Leaf", "flowers-nature", "leaf;autumn;plant", leaf),
    ("cloud", "Cloud", "flowers-nature", "cloud;weather;baby", cloud),
    ("sun", "Sun", "flowers-nature", "sun;summer;weather", sun),
    ("mushroom", "Mushroom", "flowers-nature", "mushroom;forest;autumn", mushroom),
    ("christmas-tree", "Christmas tree", "seasonal", "christmas;tree;winter", christmas_tree),
    ("gingerbread-man", "Gingerbread man", "seasonal", "christmas;gingerbread;winter", gingerbread),
    ("snowman", "Snowman", "seasonal", "christmas;snow;winter", snowman),
    ("bell", "Bell", "seasonal", "christmas;bell;winter", bell),
    ("stocking", "Stocking", "seasonal", "christmas;stocking;winter", stocking),
    ("pumpkin", "Pumpkin", "seasonal", "halloween;pumpkin;autumn", pumpkin),
    ("ghost", "Ghost", "seasonal", "halloween;ghost", ghost),
    ("cat-head", "Cat", "animals", "cat;pet;kitten", cat),
    ("bear-head", "Bear", "animals", "bear;teddy;baby", bear),
    ("bunny-head", "Bunny", "animals", "rabbit;easter;baby", bunny),
    ("fish", "Fish", "animals", "fish;sea", fish),
    ("turtle", "Turtle", "animals", "turtle;sea", turtle),
    ("bone", "Dog bone", "animals", "dog;pet;bone", bone),
    ("house", "House", "objects", "house;home;moving", house),
    ("crown", "Crown", "objects", "crown;princess;king", crown),
    ("lightning-bolt", "Lightning bolt", "objects", "lightning;weather;hero", lightning),
    ("speech-bubble", "Speech bubble", "objects", "speech;chat;message", speech_bubble),
]


# ---- output ----------------------------------------------------------------------------------------------------------------------------
def svg_text(polygon) -> str:
    """The outline as an SVG path in a 100 x 100 box, upright (SVG's y points down)."""
    x0, y0, x1, y1 = polygon.bounds
    k = 100.0 / max(x1 - x0, y1 - y0)
    p = affinity.translate(affinity.scale(polygon, k, -k, origin=(0, 0)), 0, 0)
    x0, y0, x1, y1 = p.bounds
    p = affinity.translate(p, 50 - (x0 + x1) / 2, 50 - (y0 + y1) / 2).simplify(0.03)
    pts = " L ".join(f"{x:.3f} {y:.3f}" for x, y in list(p.exterior.coords)[:-1])
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="100" height="100">\n'
        f'  <path d="M {pts} Z" fill="#b9c8de" stroke="#5b6f8c" stroke-width="1.2" stroke-linejoin="round"/>\n</svg>\n'
    )


def main() -> None:
    kept: list[dict] = []
    if CSV_PATH.is_file():
        with CSV_PATH.open(encoding="utf-8", newline="") as handle:
            kept = [row for row in csv.DictReader(handle) if not row["source"].startswith("formula:")]
    rows = []
    failed: list[str] = []
    for sid, name, category, tags, build in SHAPES:
        polygon = build()
        if polygon.geom_type != "Polygon" or polygon.interiors:
            failed.append(f"{sid}: expected one outline without holes, got {polygon.geom_type}")
            continue
        folder = SHAPES_DIR / category
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{sid}.svg").write_text(svg_text(polygon), encoding="utf-8", newline="\n")
        rows.append({"id": sid, "name": name, "category": category, "tags": tags, "source": f"formula: {build.__name__ if build.__name__ != '<lambda>' else 'primitives'}",
                     "author": "Parametric Generator project", "license": "original, project-owned", "added": ADDED, "notes": ""})
    if failed:
        raise SystemExit("\n".join(failed))
    with CSV_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows + kept)
    print(f"{len(rows)} formula shapes written, {len(kept)} other rows kept")


if __name__ == "__main__":
    main()
