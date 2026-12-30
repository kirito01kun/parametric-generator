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


def solid(shape):
    """The outline without any enclosed gaps (a gap would be a hole, which a cutter cannot have)."""
    return Polygon(shape.exterior)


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


# ---- second batch: seasonal, food, animals --------------------------------------------------------------------------------------------
def stroke(points, width, caps="round"):
    """A line through `points` drawn `width` thick."""
    from shapely.geometry import LineString
    return LineString(points).buffer(width / 2, quad_segs=RES, cap_style=caps, join_style="round")


def arc_points(cx, cy, r, a0, a1, n=48):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def santa_hat():
    cone = smooth(Polygon([(-34, -22), (34, -22), (2, 40)]), 4)
    tip = Polygon([(-4, 32), (18, 46), (26, 36), (6, 24)])
    return fillet(unary_union([cone, tip, rrect(0, -28, 86, 18, 9), circle(24, 42, 10)]), 2.5)


def candy_cane():
    hook = arc_points(-6, 14, 20, 0, 180)
    return stroke([(14, -50), (14, 14)] + hook[1:] + [(-26, 2)], 15)


def mitten():
    return fillet(unary_union([rrect(0, -2, 52, 74, 22), ellipse(-35, 8, 12, 21, 38), rrect(0, -44, 58, 18, 4)]), 3)


def candle():
    flame = unary_union([circle(0, 28, 9), Point(1, 54)]).convex_hull
    return fillet(unary_union([rrect(0, -12, 26, 62, 4), flame, rrect(0, -48, 50, 10, 5)]), 2.5)


def holly_leaf():
    return smooth(curve(lambda t: (30 * math.cos(t) * (1 - 0.15 * abs(math.sin(7 * t))), 50 * math.sin(t) * (1 - 0.15 * abs(math.sin(7 * t))))), 1.2)


def bat():
    wing = Polygon([(-9, 12), (-30, 30), (-52, 24), (-47, 8), (-40, 4), (-37, -14), (-27, -3), (-17, -16), (-9, -6)])
    return fillet(unary_union([wing, mirror_x(wing), ellipse(0, 2, 12, 17), Polygon([(-11, 24), (-6, 40), (-1, 22)]), Polygon([(11, 24), (6, 40), (1, 22)])]), 2)


def witch_hat():
    cone = Polygon([(-26, -20), (26, -20), (10, 12), (6, 26), (26, 46), (4, 44), (-8, 26), (-12, 12)])
    return fillet(unary_union([smooth(cone, 2), ellipse(0, -24, 52, 12)]), 2.5)


def candy_corn():
    return smooth(Polygon([(-36, -36), (36, -36), (9, 38), (-9, 38)]), 9)


def bauble():
    return fillet(unary_union([circle(0, -8, 38), rrect(0, 33, 20, 16, 3)]), 2)


def gingerbread_house():
    return fillet(unary_union([rrect(0, -18, 68, 50, 3), smooth(Polygon([(-46, 4), (46, 4), (0, 44)]), 2.5), rrect(22, 40, 12, 20, 1)]), 2)


def cupcake():
    liner = Polygon([(-26, -46), (26, -46), (35, -8), (-35, -8)])
    top = unary_union([circle(-21, 6, 17), circle(0, 16, 22), circle(21, 6, 17), circle(0, 0, 30), circle(0, 40, 9)])
    return fillet(unary_union([smooth(liner, 3), top]), 2.5)


def ice_cream_cone():
    return fillet(unary_union([Polygon([(-24, 12), (24, 12), (0, -52)]), circle(0, 28, 27), circle(-17, 10, 9), circle(0, 8, 9), circle(17, 10, 9)]), 2)


def lollipop():
    return fillet(unary_union([circle(0, 18, 33), rrect(0, -30, 13, 60, 6)]), 3)


def popsicle():
    return fillet(unary_union([rrect(0, 12, 50, 76, 20), rrect(0, -42, 18, 30, 4)]), 2)


def apple():
    return fillet(unary_union([circle(-14, -2, 30), circle(14, -2, 30), circle(0, -14, 27), rrect(1, 34, 8, 26, 3, 8), ellipse(13, 47, 12, 6, 22)]), 2)


def pear():
    body = fillet(unary_union([circle(0, -16, 33), circle(0, 22, 19)]), 16)
    return unary_union([body, rrect(1, 48, 7, 20, 3, 10), ellipse(12, 54, 11, 5.5, 25)])


def banana():
    return affinity.rotate(smooth(circle(0, 0, 52).difference(circle(0, 20, 46)), 2.5), 25, origin=(0, 0))


def watermelon_slice():
    return smooth(circle(0, 14, 50).intersection(box(-50, -40, 50, 14)), 3)


def carrot():
    root = smooth(Polygon([(-17, 30), (17, 30), (0, -52)]), 5)
    return solid(fillet(unary_union([root, ellipse(0, 42, 6, 17), ellipse(-11, 38, 5, 14, -28), ellipse(11, 38, 5, 14, 28)]), 1.5))


def pizza_slice():
    return fillet(unary_union([smooth(Polygon([(-40, 32), (40, 32), (0, -50)]), 4), rrect(0, 36, 88, 15, 7)]), 2)


def fried_egg():
    return fillet(unary_union([circle(-10, 10, 24), circle(16, 8, 22), circle(0, -14, 24), circle(-22, -12, 16)]), 8)


def owl():
    tufts = [Polygon([(-28, 36), (-18, 54), (-8, 40)]), Polygon([(28, 36), (18, 54), (8, 40)])]
    return fillet(unary_union([ellipse(0, -4, 36, 46)] + tufts + [ellipse(-37, -10, 10, 28, 10), ellipse(37, -10, 10, 28, -10)]), 2)


def duck():
    beak = Polygon([(38, 24), (58, 19), (38, 14)])
    tail = Polygon([(-42, -4), (-56, 12), (-28, -2)])
    return fillet(unary_union([ellipse(-6, -12, 42, 24), circle(26, 22, 17), beak, tail]), 2.5)


def dinosaur():
    return fillet(unary_union([ellipse(0, -8, 33, 22), Polygon([(12, 2), (30, 2), (36, 40), (22, 40)]), ellipse(34, 44, 17, 10, 10),
                               Polygon([(-28, 0), (-56, -16), (-26, -16)]), rrect(-15, -34, 15, 26, 6), rrect(15, -34, 15, 26, 6)]), 3)


def bird():
    return fillet(unary_union([affinity.rotate(ellipse(0, -6, 31, 22), -12, origin=(0, 0)), circle(27, 17, 14), Polygon([(38, 20), (56, 14), (38, 10)]),
                               Polygon([(-26, -10), (-56, 0), (-56, -24)])]), 2.5)


def penguin():
    return fillet(unary_union([ellipse(0, -2, 31, 48), ellipse(-35, -8, 8, 23, 14), ellipse(35, -8, 8, 23, -14), ellipse(-13, -50, 12, 5), ellipse(13, -50, 12, 5)]), 2)


def teddy_bear():
    return fillet(unary_union([circle(0, 32, 22), circle(-18, 51, 9), circle(18, 51, 9), ellipse(0, -8, 30, 34), ellipse(-35, 0, 9, 21, 25), ellipse(35, 0, 9, 21, -25),
                               ellipse(-17, -44, 14, 11), ellipse(17, -44, 14, 11)]), 3)


# ---- third batch: transport, party and baby, nature, objects ---------------------------------------------------------------------------
def car():
    cabin = smooth(Polygon([(-26, 6), (-17, 30), (23, 30), (36, 6)]), 4)
    return fillet(unary_union([rrect(0, -6, 94, 26, 9), cabin, circle(-28, -20, 13), circle(28, -20, 13)]), 2.5)


def sailboat():
    hull = Polygon([(-46, -22), (46, -22), (30, -42), (-30, -42)])
    return smooth(unary_union([hull, Polygon([(3, -24), (3, 48), (40, -24)]), Polygon([(-8, -24), (-8, 34), (-40, -24)])]), 1.5)


def airplane():
    wing = Polygon([(-4, 12), (-48, -8), (-48, -18), (-4, -6)])
    tail = Polygon([(-3, -34), (-22, -44), (-22, -50), (-3, -42)])
    return smooth(unary_union([ellipse(0, 0, 9, 52), wing, mirror_x(wing), tail, mirror_x(tail)]), 1.2)


def rocket():
    fins = [Polygon([(-16, -14), (-36, -40), (-14, -30)]), Polygon([(16, -14), (36, -40), (14, -30)])]
    flame = unary_union([circle(0, -42, 8), Point(0, -58)]).convex_hull
    return fillet(unary_union([ellipse(0, 6, 19, 44)] + fins + [flame]), 2)


def hot_air_balloon():
    return fillet(unary_union([circle(0, 16, 36), Polygon([(-26, -6), (26, -6), (10, -34), (-10, -34)]), rrect(0, -42, 20, 16, 2)]), 3)


def paper_plane():
    return smooth(Polygon([(-48, 14), (48, 36), (6, -44), (-4, -6)]), 1.2)


def balloon():
    egg_up = affinity.scale(egg(), 1, -1, origin=(0, 0))
    return fillet(unary_union([affinity.translate(egg_up, 0, 6), Polygon([(-7, -40), (7, -40), (0, -52)])]), 1.5)


def party_hat():
    return fillet(unary_union([smooth(Polygon([(-32, -38), (32, -38), (0, 42)]), 4), circle(0, 46, 9)]), 2)


def baby_onesie():
    return smooth(Polygon([(-24, 48), (-10, 40), (10, 40), (24, 48), (48, 28), (38, 12), (28, 18), (28, -30), (34, -46), (-34, -46), (-28, -30), (-28, 18), (-38, 12), (-48, 28)]), 3)


def baby_bottle():
    return fillet(unary_union([ellipse(0, 46, 8, 10), rrect(0, 34, 34, 10, 3), rrect(0, -6, 34, 60, 10)]), 2.5)


def tshirt():
    return smooth(Polygon([(-18, 44), (-8, 38), (8, 38), (18, 44), (46, 28), (36, 8), (26, 14), (26, -44), (-26, -44), (-26, 14), (-36, 8), (-46, 28)]), 3)


def trophy():
    cup = smooth(Polygon([(-27, 42), (27, 42), (21, 2), (8, -12), (-8, -12), (-21, 2)]), 4)
    return fillet(unary_union([cup, ellipse(-33, 28, 8, 12), ellipse(33, 28, 8, 12), rrect(0, -22, 10, 18, 1), rrect(0, -40, 42, 10, 3)]), 2.5)


def castle():
    parts = [box(-34, -40, 34, 12), box(-48, -40, -26, 32), box(26, -40, 48, 32)]
    for x in (-48, -38, -30 + 4, 26, 36, 44 - 8):
        parts.append(box(x, 32, x + 6, 42))
    for x in (-28, -14, 0, 14, 24):
        parts.append(box(x, 12, x + 6, 20))
    return fillet(unary_union(parts), 1.5)


def music_note():
    return fillet(unary_union([ellipse(-14, -30, 18, 12.5, 20), rrect(3, 8, 9, 78, 2), Polygon([(3, 46), (32, 34), (36, 12), (22, 22), (3, 24)])]), 3)


def tulip():
    cup = smooth(Polygon([(-27, 32), (-13, 10), (0, 32), (13, 10), (27, 32), (22, -6), (0, -18), (-22, -6)]), 3)
    return fillet(unary_union([cup, rrect(0, -36, 9, 42, 2), ellipse(-17, -34, 7, 20, 40), ellipse(17, -34, 7, 20, -40)]), 2)


def cactus():
    return fillet(unary_union([rrect(0, -2, 30, 98, 15), rrect(-26, 2, 30, 12, 6), rrect(-35, 16, 12, 34, 6), rrect(26, 8, 30, 12, 6), rrect(35, 24, 12, 34, 6)]), 3)


def acorn():
    return fillet(unary_union([ellipse(0, -12, 27, 36), ellipse(0, 22, 33, 16), rrect(0, 42, 7, 12, 3)]), 2)


def mountain():
    return smooth(Polygon([(-50, -30), (-18, 28), (0, 4), (22, 36), (50, -30)]), 2)


def rainbow_arch():
    return smooth(circle(0, 0, 50).difference(circle(0, 0, 22)).intersection(box(-60, -6, 60, 60)), 1.5)


def round_tree():
    return fillet(unary_union([circle(0, 18, 35), rrect(0, -34, 18, 40, 2)]), 3)


def umbrella():
    canopy = unary_union([circle(0, 0, 44).intersection(box(-44, 0, 44, 46))] + [circle(x, 0, 14.7) for x in (-29.3, 0, 29.3)])
    handle = stroke([(0, 0), (0, -40), (-4, -50), (-12, -54), (-20, -50)], 9)
    return fillet(unary_union([canopy, handle]), 2)


def lightbulb():
    return fillet(unary_union([circle(0, 14, 34), rrect(0, -22, 28, 22, 3), rrect(0, -38, 22, 12, 4)]), 3)


def arrow():
    return smooth(Polygon([(-50, -14), (10, -14), (10, -34), (50, 0), (10, 34), (10, 14), (-50, 14)]), 3)


def cross():
    return fillet(unary_union([rrect(0, 0, 100, 34, 10), rrect(0, 0, 34, 100, 10)]), 4)


def shield():
    return smooth(Polygon([(-38, 44), (38, 44), (38, 0), (0, -50), (-38, 0)]), 5)


def ribbon():
    return smooth(Polygon([(-50, 17), (50, 17), (40, 0), (50, -17), (-50, -17), (-40, 0)]), 2)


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
    ("santa-hat", "Santa hat", "seasonal", "christmas;hat;winter", santa_hat),
    ("candy-cane", "Candy cane", "seasonal", "christmas;candy;winter", candy_cane),
    ("mitten", "Mitten", "seasonal", "winter;mitten", mitten),
    ("candle", "Candle", "seasonal", "candle;christmas;birthday", candle),
    ("holly-leaf", "Holly leaf", "seasonal", "christmas;holly;leaf", holly_leaf),
    ("bat", "Bat", "seasonal", "halloween;bat", bat),
    ("witch-hat", "Witch hat", "seasonal", "halloween;witch;hat", witch_hat),
    ("candy-corn", "Candy corn", "seasonal", "halloween;candy;autumn", candy_corn),
    ("bauble", "Bauble", "seasonal", "christmas;ornament;winter", bauble),
    ("gingerbread-house", "Gingerbread house", "seasonal", "christmas;house;gingerbread", gingerbread_house),
    ("cupcake", "Cupcake", "food", "cupcake;birthday;sweet", cupcake),
    ("ice-cream-cone", "Ice cream cone", "food", "ice cream;summer;sweet", ice_cream_cone),
    ("lollipop", "Lollipop", "food", "lollipop;candy;sweet", lollipop),
    ("popsicle", "Popsicle", "food", "ice lolly;summer;sweet", popsicle),
    ("apple", "Apple", "food", "apple;fruit;teacher", apple),
    ("pear", "Pear", "food", "pear;fruit", pear),
    ("banana", "Banana", "food", "banana;fruit", banana),
    ("watermelon-slice", "Watermelon slice", "food", "watermelon;fruit;summer", watermelon_slice),
    ("carrot", "Carrot", "food", "carrot;vegetable;easter", carrot),
    ("pizza-slice", "Pizza slice", "food", "pizza;party", pizza_slice),
    ("fried-egg", "Fried egg", "food", "egg;breakfast", fried_egg),
    ("owl", "Owl", "animals", "owl;bird;night", owl),
    ("duck", "Duck", "animals", "duck;bird;baby", duck),
    ("dinosaur", "Dinosaur", "animals", "dinosaur;kids", dinosaur),
    ("bird", "Bird", "animals", "bird;spring", bird),
    ("penguin", "Penguin", "animals", "penguin;winter", penguin),
    ("teddy-bear", "Teddy bear", "animals", "bear;teddy;baby", teddy_bear),
    ("car", "Car", "transport", "car;vehicle;kids", car),
    ("sailboat", "Sailboat", "transport", "boat;sea;summer", sailboat),
    ("airplane", "Airplane", "transport", "plane;travel;kids", airplane),
    ("rocket", "Rocket", "transport", "rocket;space;kids", rocket),
    ("hot-air-balloon", "Hot air balloon", "transport", "balloon;travel", hot_air_balloon),
    ("paper-plane", "Paper plane", "transport", "plane;message", paper_plane),
    ("balloon", "Balloon", "party-baby", "balloon;birthday;party", balloon),
    ("party-hat", "Party hat", "party-baby", "party;birthday;hat", party_hat),
    ("baby-onesie", "Baby onesie", "party-baby", "baby;shower;clothes", baby_onesie),
    ("baby-bottle", "Baby bottle", "party-baby", "baby;shower", baby_bottle),
    ("t-shirt", "T-shirt", "party-baby", "clothes;shirt", tshirt),
    ("trophy", "Trophy", "party-baby", "trophy;winner;sport", trophy),
    ("castle", "Castle", "party-baby", "castle;princess;kids", castle),
    ("music-note", "Music note", "party-baby", "music;note", music_note),
    ("tulip", "Tulip", "flowers-nature", "flower;tulip;spring", tulip),
    ("cactus", "Cactus", "flowers-nature", "cactus;desert;plant", cactus),
    ("acorn", "Acorn", "flowers-nature", "acorn;autumn;forest", acorn),
    ("mountain", "Mountains", "flowers-nature", "mountain;travel", mountain),
    ("rainbow-arch", "Rainbow arch", "flowers-nature", "rainbow;weather;kids", rainbow_arch),
    ("round-tree", "Round tree", "flowers-nature", "tree;nature", round_tree),
    ("umbrella", "Umbrella", "objects", "umbrella;rain", umbrella),
    ("lightbulb", "Light bulb", "objects", "idea;light", lightbulb),
    ("arrow", "Arrow", "objects", "arrow;sign", arrow),
    ("plus-sign", "Plus sign", "objects", "plus;cross;sign", cross),
    ("shield", "Shield", "objects", "shield;badge", shield),
    ("ribbon", "Ribbon banner", "objects", "banner;ribbon;label", ribbon),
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
