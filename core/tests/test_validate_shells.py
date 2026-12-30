"""A file with several closed shells (a pot and its lid): the size check looks at each shell, not at the whole (docs/decisions/0015)."""
import trimesh

from parametric_generator.validate import validate

BOX = (95.0, 145.0, 175.0)  # a "tall" box


def _box(size, at=(0.0, 0.0)):
    mesh = trimesh.creation.box(extents=size)
    mesh.apply_translation([at[0], at[1], size[2] / 2])
    return mesh


def _two(a, b):
    return trimesh.util.concatenate([a, b])


def _codes(mesh):
    return [i.code for i in validate(mesh, build_volume=BOX, wall_samples=80)]


def test_one_shell_is_checked_as_before():
    assert "too_big" not in _codes(_box((90, 100, 100)))
    issues = validate(_box((100, 100, 100)), build_volume=BOX, wall_samples=80)
    big = [i for i in issues if i.code == "too_big"]
    assert len(big) == 1 and big[0].message.startswith("Size ")


def test_two_shells_that_fit_one_by_one_pass_even_when_together_they_are_too_wide():
    pot = _box((80, 80, 60), at=(-50, 0))
    lid = _box((80, 80, 8), at=(50, 0))
    together = _two(pot, lid)
    assert together.bounds[1][0] - together.bounds[0][0] > BOX[0]  # 180 mm wide in all, the box is 95
    assert "too_big" not in _codes(together)


def test_a_shell_that_is_too_big_is_named():
    fine = _box((80, 80, 8), at=(80, 0))
    huge = _box((120, 80, 60), at=(-60, 0))
    issues = [i for i in validate(_two(huge, fine), build_volume=BOX, wall_samples=80) if i.code == "too_big"]
    assert len(issues) == 1
    assert "120.0x80.0x60.0" in issues[0].message and "Part" in issues[0].message


def test_every_shell_that_is_too_big_is_reported():
    a = _box((120, 80, 60), at=(-70, 0))
    b = _box((80, 160, 60), at=(70, 0))
    assert _codes(_two(a, b)).count("too_big") == 2
