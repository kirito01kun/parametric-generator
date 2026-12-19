import itertools

import pytest

from generators.vase.generator import GENERATOR, VaseParams
from parametric_generator.validate import SAFE_MAX_SIZE_MM, has_errors, validate

PROFILES = ["bulb", "cylinder", "tapered", "amphora", "bottle", "hourglass"]


@pytest.mark.parametrize("profile,bulge,ribs", list(itertools.product(PROFILES, [-15, 0, 30], [0, 24])))
def test_largest_allowed_vase_stays_inside_the_safe_size(profile, bulge, ribs):
    """Biggest radii, tallest height: either refused with a clear message, or it fits."""
    try:
        params = VaseParams(
            profile=profile, height_mm=SAFE_MAX_SIZE_MM[2], base_radius_mm=70, neck_radius_mm=70,
            bulge_mm=bulge, ribs=ribs, rib_depth_mm=8, segments=96, rings=40,
        )
    except ValueError as err:
        assert "Too wide" in str(err) or "Too narrow" in str(err)
        return
    mesh = GENERATOR.build(params)
    size = mesh.bounds[1] - mesh.bounds[0]
    assert all(s <= limit for s, limit in zip(size, SAFE_MAX_SIZE_MM)), size
    assert not any(i.code == "too_big" for i in validate(mesh, wall_samples=100))


def test_height_above_the_safe_maximum_is_refused():
    with pytest.raises(ValueError):
        VaseParams(height_mm=SAFE_MAX_SIZE_MM[2] + 1)


def test_a_vase_wider_than_the_safe_size_is_refused_with_a_clear_message():
    with pytest.raises(ValueError, match="Too wide"):
        VaseParams(base_radius_mm=70, neck_radius_mm=70, bulge_mm=10)
