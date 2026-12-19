import io

import numpy as np
import pytest
import trimesh
from PIL import Image

from parametric_generator import collage
from parametric_generator.collage import VIEWS, ISO, HEIGHT, WIDTH, render_collage, summarize_params
from parametric_generator.report import check


def _box(x=30, y=20, z=10):
    box = trimesh.creation.box(extents=(x, y, z))
    box.apply_translation((0, 0, z / 2))
    return box


def test_views_are_right_handed_so_nothing_is_mirrored():
    for view in (*VIEWS.values(), ISO):
        cross = np.cross(view.right, view.up)
        assert np.allclose(cross, -np.array(view.forward), atol=1e-9), view.name


def test_each_view_measures_the_right_sides_of_a_box():
    mesh = _box(30, 20, 10)
    size = lambda key: tuple(round(e, 6) for e in (lambda r: (r[1] - r[0], r[3] - r[2]))(collage._extent(mesh, VIEWS[key])))
    assert size("front") == size("back") == (30, 10)
    assert size("right") == size("left") == (20, 10)
    assert size("top") == size("bottom") == (30, 20)


def test_a_straight_cylinder_gets_one_width_marker():
    cylinder = trimesh.creation.cylinder(radius=15, height=40, sections=64)
    cylinder.apply_translation((0, 0, 20))
    levels = collage._distinct(collage._section_levels(cylinder), "x")
    assert [l["name"] for l in levels] == ["width"]


def test_a_cone_gets_base_and_top_markers_with_different_widths():
    cone = trimesh.creation.cone(radius=20, height=40, sections=64)
    levels = collage._distinct(collage._section_levels(cone), "x")
    names = [l["name"] for l in levels]
    assert "base" in names and "top" in names
    base = next(l for l in levels if l["name"] == "base")
    top = next(l for l in levels if l["name"] == "top")
    assert (base["x"][1] - base["x"][0]) > 35 and (top["x"][1] - top["x"][0]) < 3


def test_collage_is_a_png_of_the_expected_size_and_is_repeatable():
    mesh = _box()
    report = check(mesh)
    a = render_collage(mesh, title="Test", subtitle="a=1 b=2", report=report, facts=[("Print box", "wide")])
    b = render_collage(mesh, title="Test", subtitle="a=1 b=2", report=report, facts=[("Print box", "wide")])
    assert a[:8] == b"\x89PNG\r\n\x1a\n" and a == b
    assert Image.open(io.BytesIO(a)).size == (WIDTH, HEIGHT)


def test_the_model_is_actually_drawn_in_the_front_cell():
    mesh = _box(30, 20, 10)
    image = Image.open(io.BytesIO(render_collage(mesh, title="Test"))).convert("RGB")
    x, y, w, h = 40 + 2 * 690, 210, 650, 780  # front cell
    centre = image.getpixel((int(x + (collage.PAD_L + w - collage.PAD_R_MARKED) / 2), int(y + (collage.PAD_T + h - collage.PAD_B) / 2)))
    assert centre not in (collage.PAGE, collage.CELL)


def test_summarize_params_skips_resolution_and_formats_numbers():
    text = summarize_params({"height_mm": 80.0, "ribs": 6, "profile": "bulb", "segments": 96})
    assert text == "height_mm=80  ribs=6  profile=bulb"
