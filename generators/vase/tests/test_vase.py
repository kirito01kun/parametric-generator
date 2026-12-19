import json
from pathlib import Path

import numpy as np
import pytest

from generators.vase.generator import GENERATOR, VaseParams
from parametric_generator.validate import has_errors, validate

PRESETS = json.loads((Path(__file__).parents[1] / "presets.json").read_text())


@pytest.mark.parametrize("name", sorted(PRESETS))
def test_presets_build_valid_meshes(name):
    mesh = GENERATOR.build(VaseParams(**PRESETS[name]))
    assert not has_errors(validate(mesh)), validate(mesh)


def test_default_dimensions():
    mesh = GENERATOR.build_default()
    assert mesh.bounds[0][2] == pytest.approx(0, abs=1e-6)
    assert mesh.bounds[1][2] == pytest.approx(150)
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
    mesh = GENERATOR.build(VaseParams(**PRESETS[name]))
    assert validate(mesh) == []


def test_slanted_thin_wall_is_caught():
    mesh = GENERATOR.build(VaseParams(wall_mm=0.8, bulge_mm=25))
    assert any(i.code == "thin_wall" for i in validate(mesh))
