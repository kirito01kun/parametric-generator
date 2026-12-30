import math

import numpy as np
import pytest
import trimesh
from pydantic import ValidationError

from generators.cookie_cutter import library as lib
from generators.cookie_cutter.generator import GENERATOR, CookieCutterParams
from parametric_generator.report import check


def _radii_at(mesh, z):
    """Distances from the axis of every point where the plane z cuts the mesh (a round cutter: its inner and outer wall)."""
    seg = trimesh.intersections.mesh_plane(mesh, [0, 0, 1], [0, 0, z]).reshape(-1, 3)
    return np.hypot(seg[:, 0], seg[:, 1])


def _circle_cutter(**over):
    p = CookieCutterParams(shape="circle", **over)
    return p, GENERATOR.build(p)


def test_default_cutter_is_one_watertight_solid_on_the_bed_and_deterministic():
    p, m = _circle_cutter()
    assert m.is_watertight and m.is_winding_consistent and m.volume > 0
    assert m.bounds[0][2] == pytest.approx(0, abs=1e-6) and m.bounds[1][2] == pytest.approx(16.0)
    again = GENERATOR.build(p)
    assert np.array_equal(m.vertices, again.vertices) and np.array_equal(m.faces, again.faces)


def test_the_cookie_inside_is_exactly_the_size_asked_for_and_the_wall_is_the_wall_asked_for():
    _, m = _circle_cutter(size_mm=70, wall_mm=1.2)
    r = _radii_at(m, 8.0)  # mid height, above the flange
    assert r.min() == pytest.approx(35.0, abs=0.06)             # the cookie: a 70 mm circle
    assert r.max() - r.min() == pytest.approx(1.2, abs=0.06)    # the wall


def test_the_flange_and_the_cutting_edge_have_the_widths_asked_for():
    _, m = _circle_cutter(size_mm=70, wall_mm=1.2, edge_mm=0.6, flange_mm=4, flange_height_mm=1.6)
    assert _radii_at(m, 0.8).max() == pytest.approx(35 + 1.2 + 4, abs=0.06)            # the flange
    top = _radii_at(m, 15.9)
    assert top.max() - top.min() == pytest.approx(0.6, abs=0.12)                       # the edge, to within one taper step
    assert _radii_at(m, 15.9).min() == pytest.approx(35.0, abs=0.06)                   # the inner face stays vertical


def test_footprint_is_the_cookie_plus_wall_and_flange_on_each_side():
    _, m = _circle_cutter(size_mm=70)
    extent = m.bounds[1] - m.bounds[0]
    assert extent[0] == pytest.approx(70 + 2 * (1.2 + 4), abs=0.08) and extent[1] == pytest.approx(extent[0], abs=0.08)


def test_a_cutter_without_a_flange_is_just_the_wall():
    _, m = _circle_cutter(size_mm=70, flange_mm=0)
    assert (m.bounds[1][0] - m.bounds[0][0]) == pytest.approx(70 + 2 * 1.2, abs=0.08) and m.is_watertight


def test_nothing_overhangs_and_the_report_is_clean_with_the_cutters_own_check_settings():
    p, m = _circle_cutter()
    report = check(m, p, options=GENERATOR.check_options(p), skip_advice=GENERATOR.skip_advice)
    assert report.issues == [] and report.measurements["overhang_area_mm2"] == 0
    assert report.check_options == {"min_wall_mm": 0.48}
    # with the general limit the thin edge would be reported, which is why the cutter states its own
    assert any(i.code == "thin_wall" for i in check(m, p).issues)


def test_check_options_follow_the_edge_and_vanish_for_a_thick_edge():
    assert GENERATOR.check_options(CookieCutterParams(edge_mm=0.4)) == {"min_wall_mm": 0.32}
    assert GENERATOR.check_options(CookieCutterParams(wall_mm=1.6, edge_mm=1.2)) == {}
    assert GENERATOR.skip_advice == ("vase_mode",)


@pytest.mark.parametrize(
    "values, message",
    [
        ({"edge_mm": 1.5, "wall_mm": 1.2}, "cannot be thicker than the wall"),
        ({"height_mm": 8, "taper_mm": 4, "flange_height_mm": 2.5}, "no room for"),
        ({"shape": "square", "size_mm": 160}, "Too big"),
        ({"shape": "nonsense"}, "shape"),
    ],
)
def test_impossible_settings_are_refused_with_a_reason(values, message):
    with pytest.raises(ValidationError, match=message):
        CookieCutterParams(**values)


def test_the_largest_size_named_in_the_message_really_fits():
    with pytest.raises(ValidationError) as err:
        CookieCutterParams(shape="square", size_mm=160)
    largest = int(str(err.value).split("about ")[1].split(" mm")[0])
    p = CookieCutterParams(shape="square", size_mm=largest)
    m = GENERATOR.build(p)
    assert m.bounds[1][0] - m.bounds[0][0] <= 175 and m.bounds[1][1] - m.bounds[0][1] <= 145


def test_a_tall_shape_is_laid_flat_and_a_shape_keeps_its_proportions():
    p = CookieCutterParams(shape="christmas-tree", size_mm=90)
    m = GENERATOR.build(p)
    extent = m.bounds[1] - m.bounds[0]
    assert extent[0] > extent[1]  # long side along X
    raw = lib._raw("christmas-tree").bounds
    ratio = (raw[2] - raw[0]) / (raw[3] - raw[1])
    inner_long, inner_short = extent[0] - 2 * 5.2, extent[1] - 2 * 5.2
    assert inner_short / inner_long == pytest.approx(min(ratio, 1 / ratio), abs=0.02)


def test_the_cutter_is_the_mirror_image_of_the_picture(tmp_path):
    # The picture shows the cookie as seen on the dough; printed edge-up the cutter is its mirror image about the X axis (it is pressed in
    # upside down). A wide shape with a bump at the TOP of the picture (small y in the file) must have that bump on the -Y side of the cutter.
    svg = tmp_path / "bump.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><path d="M0 40 H40 V0 H60 V40 H100 V50 H0 Z"/></svg>', encoding="utf-8"
    )
    from shapely.geometry import Point

    out = lib.normalize(lib.read_svg_outline(svg), 100)
    assert out.bounds[2] - out.bounds[0] > out.bounds[3] - out.bounds[1]  # wide: no quarter turn
    # a thin base along one side and a bump in the middle of the other: the base is at +Y, the bump at -Y
    assert out.contains(Point(-40, 20)) and not out.contains(Point(-40, -20))
    assert out.contains(Point(0, -20))


def test_every_library_shape_builds_a_closed_cutter_that_fits_the_box_and_every_fourth_passes_the_checks():
    problems = {}
    for number, sid in enumerate(lib.LIBRARY.ids()):
        p = CookieCutterParams(shape=sid)
        m = GENERATOR.build(p)
        extent = m.bounds[1] - m.bounds[0]
        if not (m.is_watertight and m.is_winding_consistent and m.volume > 0):
            problems[sid] = ["not a closed solid"]
        elif extent[0] > 175 or extent[1] > 145 or abs(m.bounds[0][2]) > 1e-6:
            problems[sid] = [f"does not sit in the print box: {extent.round(1)}"]
        elif number % 4 == 0:  # the full check takes a second per shape: every fourth shape, a different quarter each time the library grows
            r = check(m, p, wall_samples=100, with_advice=False, options=GENERATOR.check_options(p))
            if r.issues:
                problems[sid] = [i.message[:80] for i in r.issues]
    assert problems == {}


def test_presets_are_the_sizes_sold():
    import json
    from pathlib import Path

    presets = json.loads((Path(__file__).parents[1] / "presets.json").read_text())
    assert set(presets) == {"small", "medium", "large"}
    sizes = {n: CookieCutterParams(**v).size_mm for n, v in presets.items()}
    assert sizes == {"small": 50, "medium": 70, "large": 90}
