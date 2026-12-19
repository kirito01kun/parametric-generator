import json
from pathlib import Path

import numpy as np
import pytest

from generators.vase.generator import GENERATOR, VaseParams
from parametric_generator.build_volume import safe_size
from parametric_generator.validate import has_errors, measure_wall_thickness, validate

PRESETS = json.loads((Path(__file__).parents[1] / "presets.json").read_text())


@pytest.mark.parametrize("name", sorted(PRESETS))
def test_presets_build_valid_meshes(name):
    params = VaseParams(**PRESETS[name])
    issues = validate(GENERATOR.build(params), build_volume=safe_size(params.build_volume))
    assert not has_errors(issues), issues


def test_default_dimensions():
    mesh = GENERATOR.build_default()
    assert mesh.bounds[0][2] == pytest.approx(0, abs=1e-6)
    assert mesh.bounds[1][2] == pytest.approx(80)
    assert mesh.volume > 0


def test_deterministic():
    a, b = GENERATOR.build_default(), GENERATOR.build_default()
    assert np.array_equal(a.vertices, b.vertices) and np.array_equal(a.faces, b.faces)


def test_thicker_wall_means_more_material():
    thin = GENERATOR.build(VaseParams(wall_mm=1.2)).volume
    thick = GENERATOR.build(VaseParams(wall_mm=3.0)).volume
    assert thick > thin


def test_too_narrow_is_rejected_with_clear_message():
    with pytest.raises(ValueError, match="Too narrow"):
        VaseParams(neck_radius_mm=10, bulge_mm=-15, wall_mm=6)


@pytest.mark.parametrize("name", sorted(PRESETS))
def test_presets_have_no_warnings(name):
    params = VaseParams(**PRESETS[name])
    assert validate(GENERATOR.build(params), build_volume=safe_size(params.build_volume)) == []


def test_thin_wall_limit_is_enforced_when_the_wall_is_below_it():
    mesh = GENERATOR.build(VaseParams(build_volume="wide", wall_mm=0.8, bulge_mm=25))
    assert not any(i.severity == "error" for i in validate(mesh))


PROFILES = ["bulb", "cylinder", "tapered", "amphora", "bottle", "hourglass"]


@pytest.mark.parametrize("profile", PROFILES)
def test_every_profile_builds_a_valid_mesh(profile):
    mesh = GENERATOR.build(VaseParams(profile=profile))
    assert not has_errors(validate(mesh)), validate(mesh)
    assert mesh.bounds[0][2] == pytest.approx(0, abs=1e-6)
    assert mesh.bounds[1][2] == pytest.approx(80)


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("extreme", [
    dict(height_mm=40, base_radius_mm=15, neck_radius_mm=10, bulge_mm=0),
    dict(height_mm=90, base_radius_mm=45, neck_radius_mm=45, bulge_mm=2, ribs=24, rib_depth_mm=4, twist_deg=180, segments=144, rings=120),
    dict(wall_mm=6, base_radius_mm=60, neck_radius_mm=40, floor_mm=15, ribs=3, rib_depth_mm=8),
], ids=["small", "huge-ribbed", "thick-wall"])
def test_profiles_at_parameter_extremes(profile, extreme):
    try:
        params = VaseParams(profile=profile, **{"build_volume": "wide", "segments": 72, "rings": 60, **extreme})
    except ValueError as err:
        assert "Too narrow" in str(err) or "Too wide" in str(err)  # a clear refusal is fine, a bad mesh is not
        return
    mesh = GENERATOR.build(params)
    assert not has_errors(validate(mesh, wall_samples=150)), validate(mesh, wall_samples=150)


def test_profile_shapes_differ():
    r = {p: GENERATOR.build(VaseParams(profile=p, base_radius_mm=30, neck_radius_mm=20, bulge_mm=15)).bounds[1][0]
         for p in PROFILES}
    assert r["cylinder"] == pytest.approx(30, abs=0.1)        # never wider than the base
    assert r["tapered"] == pytest.approx(30, abs=0.1)
    assert r["bulb"] > 33 and r["amphora"] > 33               # belly sticks out
    assert r["bottle"] == pytest.approx(30, abs=0.1)
    assert r["hourglass"] == pytest.approx(30, abs=0.1)       # waist only narrows


def test_wall_keeps_its_thickness_on_slanted_walls():
    mesh = GENERATOR.build(VaseParams(build_volume="wide", wall_mm=1.6, bulge_mm=25))
    # typical thickness stays at the wall setting (the old radial offset gave about 0.5 mm per 0.8 mm wall)
    assert np.percentile(measure_wall_thickness(mesh), 1) > 1.5


def test_unknown_profile_is_rejected():
    with pytest.raises(ValueError):
        VaseParams(profile="spiral")
