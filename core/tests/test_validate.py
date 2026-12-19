import trimesh

from parametric_generator.validate import has_errors, validate


def _box():
    box = trimesh.creation.box(extents=(20, 20, 20))
    box.apply_translation((0, 0, 10))  # sit on Z = 0
    return box


def test_good_mesh_has_no_errors():
    assert not has_errors(validate(_box()))


def test_open_mesh_is_an_error():
    box = _box()
    box.update_faces([i != 0 for i in range(len(box.faces))])  # drop one triangle
    assert any(i.code == "not_watertight" for i in validate(box))


def test_floating_mesh_is_an_error():
    box = _box()
    box.apply_translation((0, 0, 5))
    assert any(i.code == "not_on_bed" for i in validate(box))


# ---- wall thickness, overhangs, bed contact, degenerate faces ----------------------------

import numpy as np
import pytest

from parametric_generator.validate import bed_contact_area, measure_wall_thickness, overhang_stats


def _plate(thickness):
    plate = trimesh.creation.box(extents=(40, 40, thickness))
    plate.apply_translation((0, 0, thickness / 2))
    return plate


def _codes(mesh, **kw):
    return {i.code: i.severity for i in validate(mesh, **kw)}


def test_wall_thickness_is_measured():
    assert measure_wall_thickness(_plate(2.0)).min() == pytest.approx(2.0, abs=0.01)
    assert measure_wall_thickness(_plate(0.5)).min() == pytest.approx(0.5, abs=0.01)


def test_wall_thickness_is_repeatable():
    a, b = measure_wall_thickness(_plate(1.0)), measure_wall_thickness(_plate(1.0))
    assert np.array_equal(a, b)


def test_thick_wall_is_fine():
    assert "thin_wall" not in _codes(_plate(2.0))


def test_thin_wall_is_a_warning():
    assert _codes(_plate(0.6))["thin_wall"] == "warning"


def test_very_thin_wall_is_an_error():
    assert _codes(_plate(0.3))["thin_wall"] == "error"


def test_wall_limit_can_be_changed_or_skipped():
    assert "thin_wall" not in _codes(_plate(0.6), min_wall_mm=0.5)
    assert "thin_wall" not in _codes(_plate(0.3), min_wall_mm=0)


def _cone_point_down(radius, height):
    cone = trimesh.creation.cone(radius=radius, height=height, sections=48)
    cone.apply_transform(trimesh.transformations.rotation_matrix(np.pi, (1, 0, 0)))
    cone.apply_translation((0, 0, -cone.bounds[0][2]))
    return cone


def test_flat_ceiling_counts_as_overhang():
    stem = trimesh.creation.box(extents=(10, 10, 20))
    stem.apply_translation((0, 0, 10))
    shelf = trimesh.creation.box(extents=(40, 40, 2))
    shelf.apply_translation((0, 0, 21))
    area, worst = overhang_stats(trimesh.util.concatenate([stem, shelf]))
    assert area > 1000 and worst == pytest.approx(90, abs=0.5)


def test_steep_overhang_warns_and_gentle_one_does_not():
    steep = _cone_point_down(radius=30, height=20)   # about 56 degrees from vertical
    gentle = _cone_point_down(radius=12, height=20)  # about 31 degrees from vertical
    assert _codes(steep)["overhang"] == "warning"
    assert "overhang" not in _codes(gentle)


def test_overhang_check_can_be_skipped_or_loosened():
    steep = _cone_point_down(radius=30, height=20)
    assert "overhang" not in _codes(steep, overhang_limit_deg=None)
    assert "overhang" not in _codes(steep, overhang_limit_deg=70)


def test_faces_on_the_bed_are_not_overhangs():
    assert overhang_stats(_box()) == (0.0, 0.0)


def test_bed_contact_area_and_warning():
    assert bed_contact_area(_box()) == pytest.approx(400, abs=0.1)
    tip = _cone_point_down(radius=30, height=20)
    assert "small_bed_contact" in _codes(tip)
    assert "small_bed_contact" not in _codes(_box())


def test_degenerate_face_is_an_error():
    box = _box()
    vertices = np.vstack([box.vertices, box.vertices[:1]])
    faces = np.vstack([box.faces, [[0, 0, len(box.vertices)]]])
    bad = trimesh.Trimesh(vertices, faces, process=False)
    assert _codes(bad)["degenerate_faces"] == "error"


def test_duplicate_face_is_an_error():
    box = _box()
    bad = trimesh.Trimesh(box.vertices, np.vstack([box.faces, box.faces[:1]]), process=False)
    assert _codes(bad)["duplicate_faces"] == "error"


def test_inside_out_mesh_skips_geometry_checks():
    flipped = _box()
    flipped.invert()
    codes = _codes(flipped)
    assert codes["bad_volume"] == "error"
    assert "thin_wall" not in codes and "overhang" not in codes


def _block(x, y, z):
    block = trimesh.creation.box(extents=(x, y, z))
    block.apply_translation((0, 0, z / 2))
    return block


def test_safe_size_is_the_print_box_minus_a_margin_on_every_side():
    from parametric_generator.validate import PRINT_BOX_MM, SAFE_MAX_SIZE_MM
    assert PRINT_BOX_MM == (180.0, 150.0, 100.0)
    assert SAFE_MAX_SIZE_MM == (170.0, 140.0, 90.0)


def test_model_at_the_limit_passes_and_over_it_is_an_error():
    assert "too_big" not in _codes(_block(170, 140, 90))
    for size in [(170.5, 50, 50), (50, 140.5, 50), (50, 50, 90.5)]:
        assert _codes(_block(*size))["too_big"] == "error"


def test_size_error_blocks_export():
    assert has_errors(validate(_block(180, 50, 50)))
