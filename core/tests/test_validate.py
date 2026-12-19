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
