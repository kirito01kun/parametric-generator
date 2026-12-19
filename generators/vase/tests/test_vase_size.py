import itertools

import pytest

from generators.vase.generator import GENERATOR, VaseParams
from parametric_generator.build_volume import BUILD_VOLUMES_MM, ENVELOPE_HEIGHT_MM, safe_size
from parametric_generator.validate import has_errors, validate

PROFILES = ["bulb", "cylinder", "tapered", "amphora", "bottle", "hourglass"]
VOLUMES = list(BUILD_VOLUMES_MM)


@pytest.mark.parametrize(
    "volume,profile,bulge,ribs", list(itertools.product(VOLUMES, PROFILES, [-15, 0, 30], [0, 24]))
)
def test_largest_allowed_vase_stays_inside_the_safe_size(volume, profile, bulge, ribs):
    """Biggest radii, tallest height: either refused with a clear message, or it fits."""
    safe = safe_size(volume)
    try:
        params = VaseParams(
            build_volume=volume, profile=profile, height_mm=safe[2], base_radius_mm=70, neck_radius_mm=70,
            bulge_mm=bulge, ribs=ribs, rib_depth_mm=8, segments=96, rings=40,
        )
    except ValueError as err:
        assert "Too wide" in str(err) or "Too narrow" in str(err)
        return
    mesh = GENERATOR.build(params)
    size = mesh.bounds[1] - mesh.bounds[0]
    assert all(s <= limit for s, limit in zip(size, safe)), size
    assert not any(i.code == "too_big" for i in validate(mesh, build_volume=safe, wall_samples=100))


@pytest.mark.parametrize("volume", VOLUMES)
def test_height_above_the_safe_maximum_is_refused(volume):
    with pytest.raises(ValueError, match="Too tall|less than or equal"):
        VaseParams(build_volume=volume, height_mm=safe_size(volume)[2] + 1)


def test_a_wide_vase_is_refused_in_the_tall_box_but_fits_in_the_wide_one():
    broad = dict(base_radius_mm=60, neck_radius_mm=50, height_mm=60)
    with pytest.raises(ValueError, match="Too wide"):
        VaseParams(build_volume="tall", **broad)
    mesh = GENERATOR.build(VaseParams(build_volume="wide", **broad))
    assert not has_errors(validate(mesh, build_volume=safe_size("wide"), wall_samples=100))


def test_a_tall_vase_is_refused_in_the_wide_box_but_fits_in_the_tall_one():
    tall = dict(base_radius_mm=30, neck_radius_mm=20, height_mm=ENVELOPE_HEIGHT_MM)
    with pytest.raises(ValueError, match="Too tall"):
        VaseParams(build_volume="wide", **tall)
    mesh = GENERATOR.build(VaseParams(build_volume="tall", **tall))
    size = mesh.bounds[1] - mesh.bounds[0]
    assert size[2] == pytest.approx(170, abs=0.01)
    assert not has_errors(validate(mesh, build_volume=safe_size("tall"), wall_samples=100))


def test_a_vase_wider_than_the_safe_size_is_refused_with_a_clear_message():
    with pytest.raises(ValueError, match="Too wide"):
        VaseParams(build_volume="wide", base_radius_mm=70, neck_radius_mm=70, bulge_mm=10)
