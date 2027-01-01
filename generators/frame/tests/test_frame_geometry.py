import json
import math
from pathlib import Path

import numpy as np
import pytest
from pydantic import ValidationError
from shapely.geometry import Point, Polygon

from generators.frame.generator import GENERATOR, FrameParams, profile_height
from parametric_generator.build_volume import safe_size
from parametric_generator.validate import has_errors, validate

PRESETS = json.loads((Path(__file__).parents[1] / "presets.json").read_text())
SAFE = safe_size("wide")


def build(**kw):
    p = FrameParams(**kw)
    return p, GENERATOR.build(p)


def section(mesh, z):
    """The shape the plane z cuts out of the frame: a list of shapely polygons (holes included). Rings are combined by the even-odd rule."""
    path = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if path is None:
        return []
    shape = None
    for ring in path.discrete:
        poly = Polygon(ring[:, :2]).buffer(0)
        shape = poly if shape is None else shape.symmetric_difference(poly)
    return [shape] if shape.geom_type == "Polygon" else list(shape.geoms)


def inside(mesh, points):
    """Which of the (x, y, z) points are in the material (the mesh is cut at each z and the shape tested)."""
    result = []
    for x, y, z in points:
        result.append(any(poly.contains(Point(x, y)) for poly in section(mesh, z)))
    return np.array(result)


def rounded_rect_area(w, h, r):
    return w * h - (4 - math.pi) * r * r


# --- size and layers -----------------------------------------------------------------------------------------------------------------

def test_default_is_one_closed_part_lying_flat_with_the_size_from_the_hand_calculation():
    p, m = build()
    assert m.is_watertight and m.is_winding_consistent and m.body_count == 1
    size = m.bounds[1] - m.bounds[0]
    assert size[0] == pytest.approx(130 + 2 * (18 - 3), abs=1e-6)  # photo + 2 x (border - lip)
    assert size[1] == pytest.approx(90 + 2 * (18 - 3), abs=1e-6)
    assert size[2] == pytest.approx(8.0)
    assert m.bounds[0][2] == pytest.approx(0.0)
    assert np.allclose(m.bounds[0][:2], -m.bounds[1][:2])  # centred


def test_volume_of_a_flat_frame_matches_the_hand_calculation():
    p, m = build(corner_radius_mm=4)
    ow, oh = 130 + 30, 90 + 30
    outer = rounded_rect_area(ow, oh, 4)
    window = (130 - 6) * (90 - 6)
    pocket = (130 + 0.8) * (90 + 0.8)
    channel = (ow / 2 - (130 / 2 + 0.4)) * (90 + 0.8)  # the open edge, from the pocket to the outer edge
    expected = 2.0 * outer + 1.2 * (outer - pocket - channel) + 4.8 * (outer - window)
    assert m.volume == pytest.approx(expected, rel=2e-3)


def test_the_window_is_the_photo_minus_the_lip_and_the_pocket_is_the_photo_plus_the_clearance():
    p, m = build()
    front = section(m, 6.0)
    assert len(front) == 1 and len(front[0].interiors) == 1
    hole = front[0].interiors[0].bounds
    assert hole[2] - hole[0] == pytest.approx(130 - 6, abs=1e-6) and hole[3] - hole[1] == pytest.approx(90 - 6, abs=1e-6)
    # in the pocket layer, a point 0.3 mm inside the pocket's edge is empty, one 0.5 mm outside it is wall (on a side that is not the open one)
    z = 2.0 + 0.6
    px, py = 65 + 0.4, 45 + 0.4
    assert not inside(m, [[0, py - 0.3, z], [-(px - 0.3), 0, z], [px - 0.3, 0, z]]).any()
    assert inside(m, [[0, py + 0.5, z], [0, -(py + 0.5), z], [-(px + 0.5), 0, z]]).all()


@pytest.mark.parametrize("side,open_point,closed_points", [
    ("right", (79, 0), [(-79, 0), (0, 59), (0, -59)]),
    ("left", (-79, 0), [(79, 0), (0, 59), (0, -59)]),
    ("back", (0, 59), [(0, -59), (79, 0), (-79, 0)]),
    ("front", (0, -59), [(0, 59), (79, 0), (-79, 0)]),
])
def test_the_pocket_is_open_on_exactly_the_chosen_edge(side, open_point, closed_points):
    p, m = build(opening_side=side)
    z = 2.0 + 0.6
    assert not inside(m, [[*open_point, z]])[0]  # a photo can slide out here
    assert inside(m, [[*pt, z] for pt in closed_points]).all()
    layer = section(m, z)
    assert len(layer) == 1 and len(layer[0].interiors) == 0  # the pocket reaches the outside: no enclosed hole


def test_the_front_layer_covers_the_pocket_up_to_the_lip_on_every_side():
    p, m = build()
    z = 6.0
    for pt in [(65 - 1.5, 0), (-(65 - 1.5), 0), (0, 45 - 1.5), (0, -(45 - 1.5))]:
        assert inside(m, [[*pt, z]])[0]  # the lip
    assert not inside(m, [[0, 0, z]])[0]  # the window


def test_the_pocket_layer_and_back_heights():
    p, m = build(back_mm=2.5, pocket_mm=1.6, thickness_mm=9.0)
    assert inside(m, [[-60, 0, 2.4]])[0] and not inside(m, [[0, 0, 2.6]])[0]   # the back plate ends at 2.5, the pocket starts
    assert not inside(m, [[0, 0, 4.0]])[0] and inside(m, [[0, 0, 0.5]])[0]      # the pocket is open above 4.1
    assert inside(m, [[65 - 1.5, 0, 4.3]])[0] and m.bounds[1][2] == pytest.approx(9.0)


def test_corner_radius_changes_only_the_corners():
    _, sharp = build(corner_radius_mm=0)
    _, round_ = build(corner_radius_mm=10)
    assert np.allclose(sharp.bounds, round_.bounds)
    assert sharp.volume - round_.volume == pytest.approx((4 - math.pi) * 100 * (2.0 + 1.2 + 4.8), rel=5e-3)


# --- the front profile ---------------------------------------------------------------------------------------------------------------

def test_profile_heights_run_from_the_lowest_point_at_the_outer_edge_to_the_flat_front():
    d = np.linspace(0, 3, 301)
    for kind in ("chamfer", "round", "cove"):
        drop = profile_height(kind, 3.0, d)
        assert drop[0] == pytest.approx(3.0) and drop[-1] == pytest.approx(0.0, abs=1e-9)
        assert np.all(np.diff(drop) <= 1e-9), kind  # the front only rises going in
    assert profile_height("chamfer", 3.0, np.array([1.0]))[0] == pytest.approx(2.0)
    assert profile_height("round", 3.0, np.array([1.5]))[0] == pytest.approx(3 - math.sqrt(9 - 1.5**2))
    assert profile_height("cove", 3.0, np.array([1.5]))[0] == pytest.approx(math.sqrt(9 - 1.5**2))
    assert profile_height("flat", 3.0, d).max() == 0


@pytest.mark.parametrize("kind", ["chamfer", "round", "cove"])
def test_the_shaped_front_follows_the_profile(kind):
    p, m = build(profile=kind, profile_mm=4.0, border_mm=22, thickness_mm=9.0, corner_radius_mm=6)
    top, size, ox = 9.0, 4.0, 65 + 22 - 3
    assert m.bounds[1][2] == pytest.approx(top)
    for up in (0.5, 1.5, 2.5, 3.5):
        z = top - size + up
        expected_d = None
        grid = np.linspace(0, size, 4001)
        rise = size - profile_height(kind, size, grid)
        expected_d = grid[np.searchsorted(rise, up)]
        cut = section(m, z)
        assert len(cut) == 1
        half_x = (cut[0].bounds[2] - cut[0].bounds[0]) / 2
        assert half_x == pytest.approx(ox - expected_d, abs=0.25), (kind, up)  # a slab is 0.2 mm thick
    below = section(m, top - size - 0.5)
    assert (below[0].bounds[2] - below[0].bounds[0]) / 2 == pytest.approx(ox, abs=1e-6)  # the outer wall is straight below the profile


def test_a_shaped_front_is_still_one_closed_part_without_overhangs_from_the_profile():
    for kind in ("chamfer", "round", "cove"):
        p, m = build(profile=kind, profile_mm=4.0, border_mm=22, thickness_mm=9.0)
        assert m.is_watertight and m.body_count == 1
        # everything the profile adds faces up or outwards: no face of the outer wall region leans more than the pocket's lip does
        issues = validate(m, build_volume=SAFE)
        assert [i.code for i in issues] == ["overhang"]


# --- limits --------------------------------------------------------------------------------------------------------------------------

def test_a_frame_bigger_than_the_box_is_refused_with_the_widest_border_that_fits():
    with pytest.raises(ValidationError) as err:
        FrameParams(photo_long_mm=152.4, photo_short_mm=101.6, border_mm=20)
    assert "175 x 145" in str(err.value) and "at most 14.3 mm" in str(err.value)
    FrameParams(photo_long_mm=152.4, photo_short_mm=101.6, border_mm=14.3)


def test_a_square_photo_is_limited_by_the_depth_of_the_box():
    with pytest.raises(ValidationError, match="at most 10.5 mm"):
        FrameParams(photo_long_mm=130, photo_short_mm=130, border_mm=12)
    FrameParams(photo_long_mm=130, photo_short_mm=130, border_mm=10.5)


def test_the_photo_must_be_given_long_side_first():
    with pytest.raises(ValidationError, match="long side"):
        FrameParams(photo_long_mm=90, photo_short_mm=130)


def test_a_border_too_narrow_for_the_pocket_is_refused():
    with pytest.raises(ValidationError, match="too narrow to hold the pocket"):
        FrameParams(border_mm=8, lip_mm=5, clearance_mm=0.6)
    FrameParams(border_mm=8, lip_mm=2, clearance_mm=0.4)  # 5.6 mm of wall: fine


def test_a_pocket_that_leaves_no_front_is_refused():
    with pytest.raises(ValidationError, match="for the front of the frame"):
        FrameParams(thickness_mm=5, back_mm=3, pocket_mm=1.0)


def test_a_profile_that_is_too_deep_or_too_wide_is_refused():
    with pytest.raises(ValidationError, match="too deep"):
        FrameParams(profile="chamfer", profile_mm=6.0, thickness_mm=8)  # the front layer is 4.8 mm
    with pytest.raises(ValidationError, match="reach the window"):
        FrameParams(profile="round", profile_mm=7.0, border_mm=10, thickness_mm=12)
    FrameParams(profile="flat", profile_mm=12.0)  # the size means nothing for a flat front


def test_a_corner_radius_bigger_than_the_frame_is_refused():
    with pytest.raises(ValidationError, match="corner radius"):
        FrameParams(photo_long_mm=40, photo_short_mm=30, border_mm=8, corner_radius_mm=30)


# --- presets and the rest ------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", sorted(PRESETS))
def test_every_preset_builds_one_closed_part_and_only_warns_about_the_bridge_over_the_pocket(name):
    p, m = build(**PRESETS[name])
    assert m.is_watertight and m.body_count == 1
    issues = validate(m, build_volume=SAFE)
    assert not has_errors(issues)
    assert [i.code for i in issues] == ["overhang"]  # the lip and the edge the photo slides in through are ceilings (decision 0019)


def test_the_same_settings_give_the_same_mesh():
    p = FrameParams(profile="cove", opening_side="back")
    assert np.array_equal(GENERATOR.build(p).vertices, GENERATOR.build(p).vertices)


def test_the_widest_bridge_is_the_photo_width_on_the_open_edge():
    """Documented in the README: the front layer above the open edge spans the photo's width."""
    for side, span in [("right", 90.8), ("left", 90.8), ("front", 130.8), ("back", 130.8)]:
        p, m = build(opening_side=side)
        z = 2.0 + 0.6
        across = np.linspace(-span / 2 + 0.3, span / 2 - 0.3, 25)
        axis = 1 if side in ("right", "left") else 0
        edge = (79.0 if side in ("right", "back") else -79.0) if side in ("right", "left") else (59.0 if side == "back" else -59.0)
        pts = [[edge, t, z] if axis == 1 else [t, edge, z] for t in across]
        assert not inside(m, pts).any(), side  # the channel is open across the whole photo width, so the ceiling above bridges it
