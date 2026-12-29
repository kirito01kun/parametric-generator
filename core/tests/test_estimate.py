import json
import math
from pathlib import Path

import pytest
import trimesh

from parametric_generator import estimate as estimate_module, registry
from parametric_generator.collage import render_collage
from parametric_generator.estimate import estimate, format_duration, line_area_factor
from parametric_generator.printers import Printer, active_printer, material_density
from parametric_generator.report import check

REFERENCE = json.loads((Path(__file__).parent / "data" / "a1mini_slicer_reference.json").read_text())

# A plain printer with only the original settings, so the hand calculations do not depend on config/printers.json.
GENERIC = {
    "name": "Test printer", "nozzle_mm": 0.4, "layer_height_mm": 0.2, "material": "PLA", "safety_margin_mm": 5,
    "filament_cost_per_kg": None, "currency": "USD", "default_volume": "wide",
    "build_volumes": {"wide": [180, 150, 100], "tall": [100, 150, 180]},
    "print_settings": {"perimeters": 2, "top_bottom_layers": 4, "infill_percent": 15, "print_speed_mm_s": 45,
                       "max_flow_mm3_s": 11, "layer_overhead_s": 3, "filament_diameter_mm": 1.75},
}
LINE = 1 - (0.2 / 0.44) * (1 - math.pi / 4)  # a rounded extruded line holds about 90 % of width x height


def _printer(**over) -> Printer:
    data = {**GENERIC, **over, "print_settings": {**GENERIC["print_settings"], **over.get("print_settings", {})}}
    return Printer.model_validate(data)


def _cube(size=40.0):
    mesh = trimesh.creation.box(extents=(size, size, size))
    mesh.apply_translation([0, 0, size / 2])
    return mesh


def test_a_rounded_line_holds_about_90_percent_of_width_times_height():
    assert line_area_factor(0.44, 0.2) == pytest.approx(LINE) and 0.89 < LINE < 0.91


def test_a_40_mm_cube_matches_the_hand_calculation():
    # width 0.44, layer 0.2, 2 perimeters, 4 top/bottom layers, 15 % infill, PLA 1.24 g/cm3, 1.75 mm filament
    # side 6400 mm2 x 0.88 + flat 3200 mm2 x 0.8 = 8192 mm3 of skin, x 0.9024 for the rounded lines;
    # infill (64000 - 8192) x 0.15 = 8371.2 mm3 (a share of the volume, so not corrected)
    printed = 8192 * LINE + 8371.2
    est = estimate(_cube(), _printer())
    assert est["printed_volume_cm3"] == pytest.approx(printed / 1000, abs=0.01)
    assert est["weight_g"] == pytest.approx(printed / 1000 * 1.24, abs=0.06)
    assert est["filament_m"] == pytest.approx(printed / (math.pi * 0.875**2) / 1000, abs=0.01)
    # flow = min(11, 45 x 0.44 x 0.2 = 3.96); 200 layers x 3 s
    assert est["time_min"] == round((printed / 3.96 + 600) / 60)
    assert est["layers"] == 200 and est["cost"] is None


def test_full_infill_prints_the_whole_volume_and_zero_infill_only_the_skin():
    full = estimate(_cube(), _printer(print_settings={"infill_percent": 100}))
    assert full["printed_volume_cm3"] == pytest.approx((8192 * LINE + 55808) / 1000, abs=0.01)
    none = estimate(_cube(), _printer(print_settings={"infill_percent": 0}))
    assert none["printed_volume_cm3"] == pytest.approx(8.192 * LINE, abs=0.01)


def test_a_thin_wall_cannot_use_more_plastic_than_the_model_holds():
    shell = trimesh.creation.annulus(r_min=20, r_max=20.4, height=60)  # 0.4 mm wall: thinner than two lines
    shell.apply_translation([0, 0, 30])
    est = estimate(shell, _printer())
    assert est["printed_volume_cm3"] == pytest.approx(shell.volume / 1000 * LINE, abs=0.01)


def test_cost_uses_the_price_per_kg_and_names_the_currency():
    est = estimate(_cube(), _printer(filament_cost_per_kg=300, currency="MAD"))
    assert est["cost"] == pytest.approx(est["weight_g"] / 1000 * 300, abs=0.05) and est["currency"] == "MAD"  # weight is shown to 0.1 g


def test_more_infill_and_a_finer_layer_cost_more_time_and_plastic():
    base = estimate(_cube(), _printer())
    assert estimate(_cube(), _printer(print_settings={"infill_percent": 40}))["weight_g"] > base["weight_g"]
    assert estimate(_cube(), _printer(layer_height_mm=0.1))["time_min"] > base["time_min"]


# --- the settings that make the estimate fit a fast printer --------------------------------------------

def test_a_layer_is_never_faster_than_the_minimum_layer_time():
    quick = {"max_flow_mm3_s": 20, "print_speed_mm_s": 250, "layer_overhead_s": 0}
    free = estimate(_cube(20), _printer(print_settings=quick))["time_min"]
    held = estimate(_cube(20), _printer(print_settings={**quick, "min_layer_time_s": 6}))["time_min"]
    assert held == round(100 * 6 / 60) and held > free  # 100 layers x 6 s


def test_the_first_layer_is_slow_and_a_start_overhead_is_added():
    base = _printer(print_settings={"layer_overhead_s": 1, "max_flow_mm3_s": 20, "print_speed_mm_s": 250})
    plain = estimate(_cube(), base)["time_min"]
    withfirst = estimate(_cube(), _printer(print_settings={**base.print_settings.model_dump(), "first_layer_flow_mm3_s": 5}))["time_min"]
    # the 1600 mm2 bed contact x 0.2 mm = 320 mm3 goes at 5 mm3/s instead of 17.6: about 0.8 min more
    assert 0 < withfirst - plain <= 2
    started = estimate(_cube(), _printer(print_settings={**base.print_settings.model_dump(), "start_overhead_s": 600}))["time_min"]
    assert started - plain == 10


def test_a_winding_outline_prints_slower_and_a_plain_one_is_not_measured(monkeypatch):
    settings = {"turn_penalty_s": 1.0}
    round_shell = trimesh.creation.annulus(r_min=20, r_max=22, height=40, sections=96)
    round_shell.apply_translation([0, 0, 20])
    turns = estimate_module.outline_turns(round_shell)
    assert 1.8 < turns < 2.2  # an outer and an inner circle
    slow = estimate(round_shell, _printer(print_settings=settings))["time_min"]
    fast = estimate(round_shell, _printer())["time_min"]
    assert slow > fast
    # with no turn penalty the outline is never sliced
    monkeypatch.setattr(estimate_module, "outline_turns", lambda mesh: pytest.fail("measured without need"))
    estimate(round_shell, _printer())


def test_an_old_profile_without_the_new_settings_gives_the_old_formula():
    s = _printer().print_settings
    assert (s.min_layer_time_s, s.first_layer_flow_mm3_s, s.start_overhead_s, s.turn_penalty_s) == (0, None, 0, 0)


# --- the shipped Bambu Lab A1 mini profile against real slices ----------------------------------------

def _reference_mesh(sample):
    if "vase" in sample:
        gen = registry.get("vase")
        return gen.build(gen.Params(**sample["vase"]))
    spec = sample["solid"]
    if spec["kind"] == "box":
        mesh = trimesh.creation.box(extents=spec["extents"])
    else:
        mesh = trimesh.creation.cylinder(radius=spec["radius"], height=spec["height"], sections=spec["sections"])
    mesh.apply_translation([0, 0, -mesh.bounds[0][2]])
    return mesh


def test_the_a1_mini_estimate_stays_close_to_real_slices():
    printer = Printer.model_validate(
        {**active_printer().model_dump(), "print_settings": active_printer().print_settings.model_dump()}
    )
    assert printer.id == "bambu-a1-mini" or printer.name.startswith("Bambu Lab A1 mini")
    time_errors, weight_errors = [], []
    for sample in REFERENCE["samples"]:
        est = estimate(_reference_mesh(sample), printer)
        time_errors.append(abs(est["time_min"] * 60 - sample["time_s"]) / sample["time_s"])
        weight_errors.append(abs(est["weight_g"] - sample["weight_g"]) / sample["weight_g"])
    time_errors.sort()
    weight_errors.sort()
    median = lambda xs: xs[len(xs) // 2]  # noqa: E731
    # measured when fitted: time median 6 %, worst 17 %; weight median 2.5 %, worst 11 %
    assert median(time_errors) < 0.10 and time_errors[-1] < 0.22
    assert median(weight_errors) < 0.05 and weight_errors[-1] < 0.15


def test_a_different_material_changes_only_the_weight():
    petg = estimate(_cube(), _printer(material="PETG"))
    pla = estimate(_cube(), _printer())
    assert petg["weight_g"] > pla["weight_g"] and petg["filament_m"] == pla["filament_m"]


def test_a_mesh_that_is_not_solid_has_no_estimate():
    open_mesh = trimesh.Trimesh(vertices=[[0, 0, 0], [1, 0, 0], [0, 1, 0]], faces=[[0, 1, 2]], process=False)
    assert estimate(open_mesh, _printer()) is None


def test_the_report_carries_the_estimate_and_is_json_ready():
    report = check(_cube())
    data = report.to_dict()
    assert data["estimate"]["weight_g"] > 0 and data["estimate"]["assumptions"]["material"] == active_printer().material
    assert check(trimesh.Trimesh(vertices=[[0, 0, 0], [1, 0, 0], [0, 1, 0]], faces=[[0, 1, 2]], process=False)).to_dict()["estimate"] is None


def test_vase_presets_have_a_believable_estimate():
    gen = registry.get("vase")
    presets = json.loads((registry.GENERATORS_DIR / "vase" / "presets.json").read_text())
    for name, values in list(presets.items())[:4]:
        mesh = gen.build(gen.Params(**values))
        est = estimate(mesh, active_printer())
        assert 0 < est["weight_g"] <= mesh.volume / 1000 * material_density(active_printer().material) + 0.1, name
        assert est["time_min"] > 0, name


def test_format_duration():
    assert format_duration(45) == "45 min" and format_duration(125) == "2 h 05 min" and format_duration(60) == "1 h 00 min"


def test_the_views_image_still_draws_with_the_estimate_rows():
    png = render_collage(_cube(), title="Cube", report=check(_cube()))
    assert png[:8] == b"\x89PNG\r\n\x1a\n"


def test_an_estimate_uses_the_settings_of_its_generator_when_the_printer_has_them():
    printer = _printer(generator_settings={"special": {"start_overhead_s": 600}})
    plain = estimate(_cube(), printer)
    special = estimate(_cube(), printer, "special")
    assert special["time_min"] - plain["time_min"] == 10 and special["assumptions"]["calibrated_for"] == "special"
    assert plain["assumptions"]["calibrated_for"] is None and estimate(_cube(), printer, "other")["time_min"] == plain["time_min"]
