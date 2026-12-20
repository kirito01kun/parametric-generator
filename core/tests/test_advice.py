import json

import numpy as np
import pytest
import trimesh

from parametric_generator import registry
from parametric_generator.advice import advise, support_estimate, vase_mode_check
from parametric_generator.printers import active_printer
from parametric_generator.report import check


def lathe(profile, sections=96):
    """A solid of revolution from a closed (radius, height) outline that starts and ends on the axis."""
    mesh = trimesh.creation.revolve(np.array(profile, dtype=float), sections=sections)
    mesh.apply_translation([0, 0, -float(mesh.bounds[0][2])])
    assert mesh.is_watertight and mesh.volume > 0
    return mesh


def cup(radius=20, height=40, wall=1.6, floor=2):
    return lathe([(0, 0), (radius, 0), (radius, height), (radius - wall, height), (radius - wall, floor), (0, floor)])


MUSHROOM = [(0, 0), (5, 0), (5, 20), (20, 20), (20, 30), (0, 30)]  # a stem with a wide flat cap


def codes(items):
    return [i["code"] for i in items]


def by_code(items, code):
    return next(i for i in items if i["code"] == code)


# supports ------------------------------------------------------------------------------

def test_a_cube_needs_no_supports():
    cube = trimesh.creation.box(extents=(30, 30, 30))
    cube.apply_translation([0, 0, 15])
    item = by_code(advise(cube, active_printer()), "supports")
    assert item["title"] == "No supports needed" and item["data"]["support_weight_g"] == 0


def test_the_support_under_a_mushroom_cap_matches_the_hand_calculation():
    # underside of the cap: pi (20^2 - 5^2) mm2, 20 mm above the bed; 15 % dense PLA 1.24 g/cm3
    est = support_estimate(lathe(MUSHROOM))
    area = np.pi * (20**2 - 5**2)
    assert est["overhang_area_mm2"] == pytest.approx(area, rel=0.01)
    assert est["volume_mm3"] == pytest.approx(area * 20, rel=0.02)
    data = by_code(advise(lathe(MUSHROOM), active_printer()), "supports")["data"]
    assert data["needed"] and data["support_weight_g"] == pytest.approx(area * 20 / 1000 * 0.15 * 1.24, rel=0.03)


def test_support_stops_at_the_model_below_not_only_at_the_bed():
    # a second, wider shelf under the cap: the cap rests 10 mm above it, so the gap to fill is 10 mm, not 20
    shelf = lathe([(0, 0), (30, 0), (30, 10), (5, 10), (5, 20), (20, 20), (20, 30), (0, 30)])
    est = support_estimate(shelf)
    area = np.pi * (20**2 - 5**2)
    assert est["volume_mm3"] == pytest.approx(area * 10, rel=0.03)


def test_a_sphere_needs_support_in_every_orientation_so_no_turn_is_suggested():
    ball = trimesh.creation.icosphere(subdivisions=3, radius=20)
    ball.apply_translation([0, 0, 20])
    items = advise(ball, active_printer())
    assert by_code(items, "supports")["data"]["needed"] and "orientation" not in codes(items)


# orientation ---------------------------------------------------------------------------

def test_a_mushroom_is_better_printed_upside_down():
    items = advise(lathe(MUSHROOM), active_printer())
    turn = by_code(items, "orientation")
    assert turn["data"]["how"] == "upside down" and turn["data"]["support_weight_g"] == 0
    assert turn["data"]["current_support_weight_g"] > 3 and "unchanged" in turn["message"]


def test_a_turn_that_does_not_fit_a_print_box_is_not_suggested(monkeypatch):
    from parametric_generator import build_volume

    # make every print box variant too low for the 30 mm mushroom, whatever variants the active printer profile has
    for name in list(build_volume.BUILD_VOLUMES_MM):
        monkeypatch.setitem(build_volume.BUILD_VOLUMES_MM, name, (30.0, 30.0, 20.0))
    items = advise(lathe(MUSHROOM), active_printer())
    assert by_code(items, "supports")["data"]["needed"] and "orientation" not in codes(items)


def test_advice_never_changes_the_model():
    mesh = lathe(MUSHROOM)
    before = mesh.vertices.copy()
    advise(mesh, active_printer())
    assert np.array_equal(before, mesh.vertices)


# vase mode -----------------------------------------------------------------------------

def test_a_plain_cup_can_print_in_vase_mode():
    res = vase_mode_check(cup())
    assert res["ok"] and res["worst_deg"] < 5
    item = by_code(advise(cup(), active_printer()), "vase_mode")
    assert "Can print" in item["title"] and "0.44 mm" in item["message"]


def test_a_cup_that_flares_out_too_fast_is_not_suited():
    flared = lathe([(0, 0), (10, 0), (60, 40), (58, 40), (9, 3), (0, 3)])  # leans out about 51 degrees
    res = vase_mode_check(flared)
    assert not res["ok"] and res["reason"] == "leans"
    assert res["worst_deg"] == pytest.approx(51.3, abs=3)
    assert "leans out up to" in by_code(advise(flared, active_printer()), "vase_mode")["message"]


def test_a_cup_with_a_post_inside_is_not_one_continuous_wall():
    post = lathe([(0, 0), (20, 0), (20, 40), (18.5, 40), (18.5, 3), (6, 3), (6, 20), (0, 20)])
    res = vase_mode_check(post)
    assert not res["ok"] and res["reason"] == "split" and 3 <= res["split_at_mm"] <= 8


def test_a_closed_solid_gets_no_vase_mode_advice():
    cube = trimesh.creation.box(extents=(30, 30, 30))
    cube.apply_translation([0, 0, 15])
    assert vase_mode_check(cube) is None and "vase_mode" not in codes(advise(cube, active_printer()))


def test_the_flat_slope_limit_is_respected_at_the_boundary():
    gentle = lathe([(0, 0), (20, 0), (40, 40), (38.5, 40), (19, 3), (0, 3)])  # about 26 degrees
    assert vase_mode_check(gentle)["ok"]


# in the report -------------------------------------------------------------------------

def test_advice_is_in_the_report_and_never_makes_it_fail():
    report = check(lathe(MUSHROOM))
    assert report.ok and report.summary() in ("Passed", "1 warning") and codes(report.advice)[0] == "supports"
    assert json.loads(json.dumps(report.to_dict()))["advice"][0]["code"] == "supports"


def test_advice_can_be_left_out():
    assert check(lathe(MUSHROOM), with_advice=False).advice == []


def test_a_mesh_that_is_not_solid_has_no_advice():
    open_mesh = trimesh.Trimesh(vertices=[[0, 0, 0], [1, 0, 0], [0, 1, 0]], faces=[[0, 1, 2]], process=False)
    assert advise(open_mesh, active_printer()) == []


def test_every_vase_preset_gets_advice_without_error():
    gen = registry.get("vase")
    presets = json.loads((registry.GENERATORS_DIR / "vase" / "presets.json").read_text())
    for name, values in presets.items():
        items = advise(gen.build(gen.Params(**values)), active_printer())
        assert codes(items)[0] == "supports", name
