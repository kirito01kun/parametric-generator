import numpy as np
import pytest

import generators.vase.generator as vase
from generators.vase.generator import GENERATOR, STYLE_FIELDS, PartStyle, VaseParams
from parametric_generator.build_volume import safe_size
from parametric_generator.validate import has_errors, validate

POINTS = [(0, 30), (0.3, 36), (0.6, 32), (1, 24)]  # three parts: 0-0.3, 0.3-0.6, 0.6-1
THETA = np.linspace(0, 2 * np.pi, 360, endpoint=False)[None, :]


def parts_vase(*styles, blend=10.0, **kw):
    return VaseParams(profile="custom", style_mode="parts", profile_points=POINTS, parts=list(styles),
                      part_blend_mm=blend, **kw)


def radius(p, t):
    return vase._outer_radius(p, np.full((1, 1), float(t)), THETA)[0]


def test_part_settings_stay_in_step_with_the_whole_vase_settings():
    part = PartStyle.model_json_schema()["properties"]
    whole = VaseParams.model_json_schema()["properties"]
    assert tuple(part) == STYLE_FIELDS
    for key in STYLE_FIELDS:
        for attr in ("type", "default", "minimum", "maximum", "enum"):
            assert part[key].get(attr) == whole[key].get(attr), (key, attr)


def test_the_schema_describes_the_parts_for_the_form():
    props = VaseParams.model_json_schema()["properties"]
    assert props["parts"]["widget"] == "part_styles" and props["parts"]["curve_key"] == "profile_points"
    assert props["parts"]["show_when"] == {"profile": ["custom"], "style_mode": ["parts"]}
    assert props["style_mode"]["enum"] == ["whole", "parts"] and props["style_mode"]["default"] == "whole"
    assert len(props["parts"]["default"]) == 4  # the default curve has five points
    # whole-vase settings stay visible for the built-in profiles, and for a custom vase while it is "whole"
    assert props["ribs"]["show_when"] == [{"profile": vase.BUILT_IN_PROFILES}, {"style_mode": ["whole"]}]


def test_parts_that_all_look_the_same_are_the_whole_vase():
    style = dict(ribs=8, rib_depth_mm=3, cross_section="6 sides", corner_radius_mm=4, flutes=0)
    whole = VaseParams(profile="custom", profile_points=POINTS, **style)
    split = parts_vase(*[PartStyle(**style)] * 3)
    t = np.linspace(0, 1, 60)[:, None]
    assert np.allclose(vase._outer_radius(whole, t, THETA), vase._outer_radius(split, t, THETA), atol=1e-9)


def test_each_part_has_its_own_look():
    p = parts_vase(PartStyle(), PartStyle(ribs=10, rib_depth_mm=4), PartStyle(cross_section="4 sides", corner_radius_mm=2))
    round_part, ribbed_part, square_part = radius(p, 0.1), radius(p, 0.45), radius(p, 0.9)
    assert np.ptp(round_part) < 1e-9                      # a plain circle
    assert np.ptp(ribbed_part) == pytest.approx(4, abs=0.1)  # rib depth peak to valley
    assert np.ptp(square_part) > 5                         # corners stick out of the sides


def test_the_looks_fade_into_each_other_without_a_step():
    p = parts_vase(PartStyle(), PartStyle(ribs=10, rib_depth_mm=4), PartStyle(), blend=10)
    t = np.linspace(0.2, 0.4, 400)[:, None]
    r = vase._outer_radius(p, t, THETA)
    steps = np.abs(np.diff(r, axis=0)).max()
    assert steps < 0.12  # per 0.05 mm of height


def test_a_longer_blend_is_gentler():
    sharp = parts_vase(PartStyle(), PartStyle(ribs=10, rib_depth_mm=4), PartStyle(), blend=2)
    soft = parts_vase(PartStyle(), PartStyle(ribs=10, rib_depth_mm=4), PartStyle(), blend=20)
    t = np.linspace(0.25, 0.35, 200)[:, None]
    worst = lambda p: np.abs(np.diff(vase._outer_radius(p, t, THETA), axis=0)).max()  # noqa: E731
    assert worst(soft) < worst(sharp)


def test_weights_are_between_0_and_1_and_add_up_to_1():
    p = parts_vase(PartStyle(), PartStyle(), PartStyle(), blend=40)  # a blend longer than the parts allow: it is shortened
    t = np.linspace(0, 1, 500)
    weights = np.array(vase._weights(p, vase._layout(p), t))
    assert weights.min() >= -1e-12 and weights.max() <= 1 + 1e-12
    assert np.allclose(weights.sum(axis=0), 1)
    assert weights[0][0] == 1 and weights[-1][-1] == 1  # the base is all part 1, the top all the last part


def test_twist_adds_up_from_part_to_part_so_ribs_carry_on():
    ribbed = dict(ribs=6, rib_depth_mm=3)
    p = parts_vase(PartStyle(**ribbed, twist_deg=90), PartStyle(**ribbed, twist_deg=0), PartStyle(**ribbed, twist_deg=0), blend=4)
    t = 0.45  # well inside part 2: its ribs start where part 1's twist ended
    expected = vase._profile(p, np.float64(t)) + 1.5 * np.sin(6 * (THETA[0] + np.radians(90)))
    assert np.allclose(radius(p, t), expected, atol=1e-6)


def test_twist_is_per_part():
    p = parts_vase(PartStyle(ribs=6, rib_depth_mm=3, twist_deg=60), PartStyle(), PartStyle(), blend=4)
    # halfway through part 1 (0.15) the ribs are turned by half of its twist
    t = 0.15
    expected = vase._profile(p, np.float64(t)) + 1.5 * np.sin(6 * (THETA[0] + np.radians(30)))
    assert np.allclose(radius(p, t), expected, atol=1e-6)


def test_ripples_are_counted_over_their_own_part():
    p = parts_vase(PartStyle(), PartStyle(wave_amplitude_mm=2, wave_count=3, wave_phase_deg=90), PartStyle(), blend=2)
    # part 2 is 0.3..0.6: 3 ripples fit in it, starting at a crest (phase 90): crests at 0.3, 0.4, 0.5, 0.6, troughs between
    r = lambda t: radius(p, t)[0] - vase._profile(p, np.float64(t))  # noqa: E731
    assert r(0.4) == pytest.approx(2.0, abs=0.02)
    assert r(0.5) == pytest.approx(2.0, abs=0.02)
    assert r(0.45) == pytest.approx(-2.0, abs=0.02)


def test_a_part_styled_vase_is_a_printable_solid():
    p = parts_vase(PartStyle(), PartStyle(ribs=10, rib_depth_mm=3, twist_deg=60),
                   PartStyle(cross_section="6 sides", corner_radius_mm=3, twist_deg=-30), height_mm=100)
    mesh = GENERATOR.build(p)
    assert mesh.is_watertight and mesh.is_winding_consistent
    assert not has_errors(validate(mesh, build_volume=safe_size("tall")))


def test_the_number_of_parts_must_match_the_points():
    with pytest.raises(ValueError, match="one set of surface settings for each part"):
        VaseParams(profile="custom", style_mode="parts", parts=[PartStyle()] * 3)  # the default curve has five points: 4 parts
    # while the vase is styled as a whole the list is not used, so it may be any length
    VaseParams(profile="custom", style_mode="whole", profile_points=POINTS, parts=[PartStyle()] * 5)
    VaseParams(profile="bulb", style_mode="parts", parts=[PartStyle()] * 3)


def test_a_part_that_makes_the_vase_too_wide_is_refused_where_it_sits():
    big_ripples = PartStyle(wave_amplitude_mm=5, wave_count=4, wave_phase_deg=90)  # a crest a quarter of the way into the part
    wide_profile = [(0, 40), (0.3, 41), (0.6, 32), (1, 20)]
    base = dict(profile="custom", style_mode="parts", profile_points=wide_profile)
    with pytest.raises(ValueError, match="Too wide"):  # a crest on the widest part: 2 * (about 40.5 + 5) = 91 > 89.5
        VaseParams(parts=[PartStyle(), big_ripples, PartStyle()], **base)
    VaseParams(parts=[PartStyle(), PartStyle(), big_ripples], **base)  # same ripples on the narrow top part are fine


def test_resolution_covers_every_part():
    p = parts_vase(PartStyle(cross_section="5 sides"), PartStyle(cross_section="6 sides", flutes=0), PartStyle(), segments=24)
    around, _ = vase._resolution(p)
    assert around % 30 == 0 and around >= 24      # a point on every corner of both polygons
    p = parts_vase(PartStyle(), PartStyle(flutes=30), PartStyle(), segments=24)
    assert vase._resolution(p)[0] == 240          # 8 points per flute
    p = parts_vase(PartStyle(), PartStyle(wave_amplitude_mm=1, wave_count=4), PartStyle(), rings=20)
    assert vase._resolution(p)[1] == 160          # 12 rows per ripple, 4 ripples over 0.3 of the height


def test_a_whole_vase_is_built_exactly_as_before():
    """The parts code must not change a vase that has no parts: one part, no blending."""
    p = VaseParams(profile="custom", ribs=8, twist_deg=90)
    assert len(vase._layout(p)) == 1


def test_a_part_styled_vase_can_be_saved_as_a_design_checked_and_exported(tmp_path, monkeypatch):
    """Saved designs, the checks (with the print estimate) and the exports all take the parts list as it is."""
    import json
    from pathlib import Path

    from fastapi.testclient import TestClient

    from api.main import app

    monkeypatch.setenv("PG_DESIGNS_DIR", str(tmp_path))
    client = TestClient(app)
    values = json.loads((Path(vase.__file__).parent / "presets.json").read_text())["banded-urn"]

    saved = client.post("/api/generators/vase/designs", json={"name": "My banded", "values": values})
    assert saved.status_code == 201
    assert client.get("/api/generators/vase/designs").json()[0]["values"]["parts"] == values["parts"]

    report = client.post("/api/generators/vase/check", json=values).json()
    assert report["ok"] and report["estimate"]["weight_g"] > 0

    assert client.post("/api/generators/vase/export/stl", json=values).status_code == 200

    wrong = {**values, "parts": values["parts"][:2]}  # two parts for a curve with four stretches
    assert client.post("/api/generators/vase/preview", json=wrong).status_code == 422
