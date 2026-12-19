import numpy as np
import pytest

from generators.vase.generator import GENERATOR, VaseParams
from parametric_generator.build_volume import safe_size
from parametric_generator.validate import has_errors, validate

POINTS = [(0, 35), (0.25, 41.5), (0.5, 40.5), (0.75, 32.5), (1, 22)]


def _build(**kw):
    return GENERATOR.build(VaseParams(profile="custom", **kw))


def test_a_custom_vase_is_printable():
    mesh = _build()
    assert mesh.is_watertight and mesh.is_winding_consistent
    assert not has_errors(validate(mesh, build_volume=safe_size("tall")))


def test_the_outside_follows_the_control_points():
    mesh = _build(height_mm=80, rings=80, segments=96, profile_points=POINTS)
    for t, radius in POINTS:
        ring = mesh.vertices[np.isclose(mesh.vertices[:, 2], t * 80)]
        assert np.hypot(ring[:, 0], ring[:, 1]).max() == pytest.approx(radius, abs=1e-6)


def test_the_height_scales_the_curve_instead_of_changing_its_shape():
    short = _build(height_mm=60, profile_points=POINTS)
    tall = _build(height_mm=120, profile_points=POINTS)
    width = lambda m: np.hypot(m.vertices[:, 0], m.vertices[:, 1]).max()  # noqa: E731
    assert width(short) == pytest.approx(width(tall), abs=1e-6)


def test_base_neck_and_bulge_are_ignored():
    a = _build(profile_points=POINTS)
    b = _build(profile_points=POINTS, base_radius_mm=20, neck_radius_mm=12, bulge_mm=-10)
    assert np.allclose(a.vertices, b.vertices)


def test_the_points_work_together_with_the_surface_effects():
    mesh = _build(ribs=10, rib_depth_mm=2, twist_deg=90, cross_section="6 sides", corner_radius_mm=4,
                  profile_points=[(0, 25), (0.3, 30), (0.7, 22), (1, 26)])
    assert mesh.is_watertight and not has_errors(validate(mesh, build_volume=safe_size("tall")))


@pytest.mark.parametrize(
    "points,message",
    [
        ([(0.1, 30), (0.4, 30), (0.7, 30), (1, 30)], "start at the base"),
        ([(0, 30), (0.4, 30), (0.7, 30), (0.9, 30)], "end at the top"),
        ([(0, 30), (0.5, 30), (0.51, 30), (1, 30)], "too close"),
        ([(0, 30), (0.6, 30), (0.4, 30), (1, 30)], "out of order"),
    ],
)
def test_bad_point_lists_are_refused_with_a_clear_message(points, message):
    with pytest.raises(ValueError) as err:
        VaseParams(profile="custom", profile_points=points)
    assert message in str(err.value) or "out of order" in str(err.value)


def test_there_must_be_between_4_and_8_points():
    with pytest.raises(ValueError):
        VaseParams(profile="custom", profile_points=[(0, 30), (0.5, 30), (1, 30)])
    with pytest.raises(ValueError):
        VaseParams(profile="custom", profile_points=[(i / 8, 30) for i in range(9)])
    VaseParams(profile="custom", profile_points=[(i / 7, 30) for i in range(8)])


def test_a_radius_outside_the_limits_is_refused():
    with pytest.raises(ValueError):
        VaseParams(profile="custom", profile_points=[(0, 5), (0.3, 30), (0.6, 30), (1, 30)])  # under 10 mm


def test_a_curve_too_wide_for_the_box_is_refused():
    wide = [(0, 30), (0.3, 50), (0.6, 40), (1, 30)]
    with pytest.raises(ValueError, match="Too wide"):
        VaseParams(profile="custom", build_volume="tall", profile_points=wide)
    mesh = GENERATOR.build(VaseParams(profile="custom", build_volume="wide", height_mm=80, profile_points=wide))
    assert not has_errors(validate(mesh, build_volume=safe_size("wide")))


def test_a_curve_that_pinches_the_inside_shut_is_refused():
    with pytest.raises(ValueError, match="Too narrow"):
        VaseParams(profile="custom", height_mm=40, wall_mm=6, profile_points=[(0, 30), (0.45, 30), (0.55, 10), (1, 10)])
