"""M8: cross-sections (polygons), flutes and waves, and that the old presets did not change."""
import json
import math
from pathlib import Path

import numpy as np
import pytest

from generators.vase import generator as vase
from generators.vase.generator import GENERATOR, VaseParams
from parametric_generator.build_volume import safe_size
from parametric_generator.validate import has_errors, measure_wall_thickness, validate

SIDES = list(range(3, 13))
SECTIONS = [f"{n} sides" for n in SIDES]


def build(**kw):
    return GENERATOR.build(VaseParams(**{"profile": "cylinder", "bulge_mm": 0, **kw}))


def radius(p, t, theta):
    return vase._outer_radius(p, np.asarray(t, float)[..., None], np.asarray(theta, float)[None, :])


# ---- polygon outline --------------------------------------------------------------------

@pytest.mark.parametrize("n", SIDES)
def test_sharp_polygon_has_corners_at_the_radius_and_sides_at_the_apothem(n):
    corner = 30.0
    half = math.pi / n
    at_corner = vase._polygon_radius(np.array(corner), np.array(0.0), n, 0)
    mid_side = vase._polygon_radius(np.array(corner), np.array(half), n, 0)
    assert float(at_corner) == pytest.approx(corner)
    assert float(mid_side) == pytest.approx(corner * math.cos(half))


@pytest.mark.parametrize("n", SIDES)
def test_polygon_outline_repeats_every_side_and_is_symmetric(n):
    theta = np.linspace(0, 2 * math.pi, 720, endpoint=False)
    r = vase._polygon_radius(np.full_like(theta, 30.0), theta, n, 4.0)
    step = 720 // n if 720 % n == 0 else None
    if step:
        assert np.allclose(r, np.roll(r, step), atol=1e-9)
    assert np.allclose(r, r[::-1][np.r_[-1, 0:719][::1]] if False else np.roll(r[::-1], 1), atol=1e-9)


def test_rounding_pulls_corners_in_and_keeps_the_sides():
    theta = np.linspace(0, 2 * math.pi, 3600, endpoint=False)
    corner = np.full_like(theta, 30.0)
    sharp = vase._polygon_radius(corner, theta, 6, 0)
    soft = vase._polygon_radius(corner, theta, 6, 5)
    assert soft.max() < sharp.max() - 0.5               # corners cut back
    assert np.all(soft <= sharp + 1e-9)                 # never outside the sharp polygon
    mid = int(round(math.pi / 6 / (2 * math.pi) * 3600))
    assert soft[mid] == pytest.approx(sharp[mid])        # middle of a side untouched


def test_rounded_outline_has_no_jumps():
    theta = np.linspace(0, 2 * math.pi, 7200, endpoint=False)
    r = vase._polygon_radius(np.full_like(theta, 30.0), theta, 5, 6.0)
    assert np.abs(np.diff(r)).max() < 0.05               # smooth, no steps


def test_full_rounding_gives_a_circle_inside_the_corners():
    theta = np.linspace(0, 2 * math.pi, 360, endpoint=False)
    r = vase._polygon_radius(np.full_like(theta, 30.0), theta, 6, 100.0)
    assert r.max() - r.min() < 0.1
    assert r.max() <= 30.0 + 1e-9


# ---- polygon vases ----------------------------------------------------------------------

@pytest.mark.parametrize("section", SECTIONS)
@pytest.mark.parametrize("twist", [0, 90])
def test_every_polygon_builds_a_valid_mesh(section, twist):
    mesh = build(cross_section=section, twist_deg=twist, base_radius_mm=30)
    assert not has_errors(validate(mesh, wall_samples=100)), validate(mesh, wall_samples=100)


def test_polygon_is_never_wider_than_the_round_vase():
    round_mesh = build(base_radius_mm=30)
    for section in SECTIONS:
        size = build(cross_section=section, corner_radius_mm=0, base_radius_mm=30).bounds
        assert (size[1] - size[0])[:2].max() <= (round_mesh.bounds[1] - round_mesh.bounds[0])[:2].max() + 1e-6


def test_a_sharp_triangle_is_one_and_a_half_radii_wide():
    b = build(cross_section="3 sides", corner_radius_mm=0, base_radius_mm=30).bounds
    assert b[1][0] == pytest.approx(30, abs=0.05)         # corner on +X
    assert b[0][0] == pytest.approx(-15, abs=0.05)        # flat side on -X
    assert b[1][1] == pytest.approx(30 * math.sin(math.pi / 3), abs=0.05)


def test_mesh_has_a_point_on_every_corner():
    mesh = build(cross_section="7 sides", corner_radius_mm=0, base_radius_mm=30, segments=50)
    ring = mesh.vertices[: 7 * math.ceil(50 / 7)]
    radii = np.hypot(ring[:, 0], ring[:, 1])
    assert np.isclose(radii, 30).sum() == 7


def test_polygon_walls_keep_their_thickness():
    for section in ("3 sides", "6 sides"):
        mesh = build(cross_section=section, corner_radius_mm=3, base_radius_mm=30, twist_deg=60)
        assert np.percentile(measure_wall_thickness(mesh, 300), 1) > 1.35   # wall_mm is 1.6


def test_twist_turns_polygons():
    flat = build(cross_section="4 sides", base_radius_mm=30)
    twisted = build(cross_section="4 sides", base_radius_mm=30, twist_deg=45)
    assert not np.allclose(flat.vertices, twisted.vertices)
    assert twisted.bounds[1][2] == pytest.approx(flat.bounds[1][2])


def test_round_ignores_the_corner_radius():
    a, b = build(corner_radius_mm=0), build(corner_radius_mm=30)
    assert np.array_equal(a.vertices, b.vertices)


# ---- flutes -----------------------------------------------------------------------------

def test_flutes_cut_inwards_only_and_to_the_set_depth():
    p = VaseParams(profile="cylinder", base_radius_mm=30, flutes=10, flute_depth_mm=3)
    r = radius(p, [0.5], np.linspace(0, 2 * math.pi, 2000, endpoint=False))
    assert r.max() == pytest.approx(30)
    assert r.min() == pytest.approx(27, abs=0.01)


def test_flutes_have_flat_lands_between_the_grooves():
    p = VaseParams(profile="cylinder", base_radius_mm=30, flutes=6, flute_depth_mm=3)
    r = radius(p, [0.5], np.linspace(0, 2 * math.pi, 3600, endpoint=False))
    assert 0.3 < np.isclose(r, 30).mean() < 0.6           # about half of the circumference


def test_flutes_never_make_the_vase_bigger():
    smooth, fluted = build(base_radius_mm=30), build(base_radius_mm=30, flutes=12, flute_depth_mm=3)
    assert np.all(fluted.bounds[0] >= smooth.bounds[0] - 1e-6) and np.all(fluted.bounds[1] <= smooth.bounds[1] + 1e-6)
    assert fluted.bounds[1][2] == pytest.approx(smooth.bounds[1][2])
    base_ring = fluted.vertices[:96]                      # first outer ring, at the bottom
    radii = np.hypot(base_ring[:, 0], base_ring[:, 1])
    assert radii.min() < 28 and radii.max() <= 30.01      # grooves are there, nothing sticks out


def test_flutes_do_not_thin_the_wall():
    mesh = build(base_radius_mm=30, flutes=12, flute_depth_mm=2)
    assert np.percentile(measure_wall_thickness(mesh, 300), 1) > 1.0
    assert not has_errors(validate(mesh, wall_samples=150))


def test_flutes_get_enough_mesh_points():
    mesh = build(base_radius_mm=30, flutes=36, flute_depth_mm=0.8, segments=24)
    assert vase._resolution(VaseParams(flutes=36, segments=24))[0] == 288
    assert not has_errors(validate(mesh, wall_samples=150))


def test_grooves_too_tight_for_the_wall_are_blocked_by_the_checks():
    mesh = build(base_radius_mm=30, flutes=36, flute_depth_mm=3)   # 5 mm apart and 3 mm deep
    assert any(i.code == "thin_wall" for i in validate(mesh, wall_samples=150))


def test_flutes_follow_the_twist():
    p0 = VaseParams(profile="cylinder", flutes=8, flute_depth_mm=3, base_radius_mm=30)
    p1 = p0.model_copy(update={"twist_deg": 20})   # not a whole number of flutes
    theta = np.linspace(0, 2 * math.pi, 720, endpoint=False)
    bottom, top = radius(p1, [0.0], theta)[0], radius(p1, [1.0], theta)[0]
    assert np.argmin(bottom) != np.argmin(top)             # the grooves spiral


def test_flutes_and_ribs_stack():
    both = build(base_radius_mm=30, flutes=8, flute_depth_mm=2, ribs=12, rib_depth_mm=2)
    assert not has_errors(validate(both, wall_samples=150))


# ---- waves ------------------------------------------------------------------------------

def test_waves_swing_by_the_amplitude_around_the_profile():
    p = VaseParams(profile="cylinder", base_radius_mm=30, wave_amplitude_mm=2, wave_count=5)
    r = radius(p, np.linspace(0, 1, 2001), [0.0])[:, 0]
    assert r.max() == pytest.approx(32, abs=0.01) and r.min() == pytest.approx(28, abs=0.01)


def test_wave_count_and_phase():
    base = dict(profile="cylinder", base_radius_mm=30, wave_amplitude_mm=2)
    t = np.linspace(0, 1, 4001)
    r = radius(VaseParams(wave_count=4, **base), t, [0.0])[:, 0]
    crests = int(((r[1:-1] > r[:-2]) & (r[1:-1] > r[2:])).sum())
    assert crests == 4
    shifted = radius(VaseParams(wave_count=4, wave_phase_deg=90, **base), t, [0.0])[:, 0]
    assert shifted[0] == pytest.approx(32, abs=0.01)       # starts on a crest
    assert r[0] == pytest.approx(30, abs=0.01)


def test_waves_leave_the_vase_round():
    p = VaseParams(profile="cylinder", base_radius_mm=30, wave_amplitude_mm=2, wave_count=5)
    r = radius(p, [0.3], np.linspace(0, 2 * math.pi, 50))[0]
    assert np.allclose(r, r[0])


def test_waves_get_enough_rows():
    p = VaseParams(wave_amplitude_mm=1, wave_count=20, rings=20)
    assert vase._resolution(p)[1] == 240
    assert vase._resolution(VaseParams(wave_count=20, rings=20))[1] == 20   # no amplitude, no need


def test_waves_make_a_valid_printable_mesh():
    mesh = build(base_radius_mm=28, wave_amplitude_mm=1.2, wave_count=5)
    assert validate(mesh, wall_samples=150) == []


def test_waves_count_towards_the_width():
    with pytest.raises(ValueError, match="Too wide"):
        VaseParams(build_volume="tall", profile="cylinder", base_radius_mm=46, wave_amplitude_mm=2)  # 2 * (46 + 2) = 96 > 95


def test_steep_ripples_warn_about_overhangs():
    mesh = build(base_radius_mm=28, wave_amplitude_mm=4, wave_count=12)
    assert any(i.code == "overhang" for i in validate(mesh, wall_samples=100))


# ---- all together, extremes and compatibility --------------------------------------------

@pytest.mark.parametrize("volume", ["tall", "wide"])
@pytest.mark.parametrize("section", ["round", "3 sides", "12 sides"])
def test_everything_at_once_is_refused_clearly_or_fits(volume, section):
    safe = safe_size(volume)
    try:
        params = VaseParams(
            build_volume=volume, profile="bulb", cross_section=section, corner_radius_mm=30,
            base_radius_mm=70, neck_radius_mm=70, height_mm=safe[2], bulge_mm=30, ribs=24, rib_depth_mm=8,
            flutes=36, flute_depth_mm=6, wave_amplitude_mm=5, wave_count=20, twist_deg=360,
        )
    except ValueError as err:
        assert "Too wide" in str(err) or "Too narrow" in str(err)
        return
    size = GENERATOR.build(params).bounds
    assert all(s <= limit for s, limit in zip(size[1] - size[0], safe))


@pytest.mark.parametrize("section", ["round", "5 sides"])
def test_a_big_but_allowed_combination_fits_the_box_and_validates(section):
    params = VaseParams(
        build_volume="tall", profile="cylinder", cross_section=section, corner_radius_mm=4, base_radius_mm=36,
        height_mm=100, flutes=10, flute_depth_mm=1.5, wave_amplitude_mm=1.5, wave_count=6, ribs=6,
        rib_depth_mm=1.5, twist_deg=90,
    )
    mesh = GENERATOR.build(params)
    size = mesh.bounds[1] - mesh.bounds[0]
    assert all(s <= limit for s, limit in zip(size, safe_size("tall")))
    assert not has_errors(validate(mesh, build_volume=safe_size("tall"), wall_samples=150))


def test_effects_are_off_by_default():
    p = VaseParams()
    assert (p.cross_section, p.flutes, p.wave_amplitude_mm) == ("round", 0, 0)


GOLDEN_V02 = {  # volume in mm3 of the nine v0.2 presets, measured before M8
    "classic": 40918.5, "ribbed-cylinder": 33933.8, "twisted-tulip": 42441.1, "amphora": 33975.7,
    "slim-bottle": 22600.2, "bud-vase": 17484.0, "hourglass-twist": 38143.6, "tapered-ribbed": 34596.1,
    "fluted-column": 36767.4,
}


@pytest.mark.parametrize("name", sorted(GOLDEN_V02))
def test_old_presets_did_not_change(name):
    presets = json.loads((Path(__file__).parents[1] / "presets.json").read_text())
    volume = GENERATOR.build(VaseParams(**presets[name])).volume
    assert volume == pytest.approx(GOLDEN_V02[name], rel=0.001)


def test_new_presets_exist_for_each_effect():
    presets = json.loads((Path(__file__).parents[1] / "presets.json").read_text())
    assert any(v.get("cross_section", "round") != "round" for v in presets.values())
    assert any(v.get("flutes") for v in presets.values())
    assert any(v.get("wave_amplitude_mm") for v in presets.values())
