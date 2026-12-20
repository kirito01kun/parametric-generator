import json
import math

import pytest
import trimesh

from parametric_generator import registry
from parametric_generator.collage import render_collage
from parametric_generator.estimate import estimate, format_duration
from parametric_generator.printers import Printer, active_printer
from parametric_generator.report import check


def _printer(**over) -> Printer:
    data = active_printer().model_dump()
    ps = {**data["print_settings"], **over.pop("print_settings", {})}
    data.update(over, print_settings=ps)
    return Printer.model_validate(data)


def _cube(size=40.0):
    mesh = trimesh.creation.box(extents=(size, size, size))
    mesh.apply_translation([0, 0, size / 2])
    return mesh


def test_a_40_mm_cube_matches_the_hand_calculation():
    # width 0.44, layer 0.2, 2 perimeters, 4 top/bottom layers, 15 % infill, PLA 1.24 g/cm3, 1.75 mm filament
    # side 6400 mm2 x 0.88 + flat 3200 mm2 x 0.8 = 8192 mm3 of skin; infill (64000 - 8192) x 0.15 = 8371.2 mm3
    printed = 8192 + 8371.2
    est = estimate(_cube(), _printer())
    assert est["printed_volume_cm3"] == pytest.approx(printed / 1000, abs=0.01)
    assert est["weight_g"] == pytest.approx(printed / 1000 * 1.24, abs=0.06)
    assert est["filament_m"] == pytest.approx(printed / (math.pi * 0.875**2) / 1000, abs=0.01)
    # flow = min(11, 45 x 0.44 x 0.2 = 3.96); 200 layers x 3 s
    assert est["time_min"] == round((printed / 3.96 + 600) / 60)
    assert est["layers"] == 200 and est["cost"] is None


def test_full_infill_prints_the_whole_volume_and_zero_infill_only_the_skin():
    full = estimate(_cube(), _printer(print_settings={"infill_percent": 100}))
    assert full["printed_volume_cm3"] == pytest.approx(64.0, abs=0.01)
    none = estimate(_cube(), _printer(print_settings={"infill_percent": 0}))
    assert none["printed_volume_cm3"] == pytest.approx(8.192, abs=0.01)


def test_a_thin_wall_cannot_use_more_plastic_than_the_model_holds():
    shell = trimesh.creation.annulus(r_min=20, r_max=20.4, height=60)  # 0.4 mm wall: thinner than two lines
    shell.apply_translation([0, 0, 30])
    est = estimate(shell, _printer())
    assert est["printed_volume_cm3"] == pytest.approx(shell.volume / 1000, abs=0.01)


def test_cost_uses_the_price_per_kg_and_names_the_currency():
    est = estimate(_cube(), _printer(filament_cost_per_kg=300, currency="MAD"))
    assert est["cost"] == pytest.approx(est["weight_g"] / 1000 * 300, abs=0.01) and est["currency"] == "MAD"


def test_more_infill_and_a_finer_layer_cost_more_time_and_plastic():
    base = estimate(_cube(), _printer())
    assert estimate(_cube(), _printer(print_settings={"infill_percent": 40}))["weight_g"] > base["weight_g"]
    assert estimate(_cube(), _printer(layer_height_mm=0.1))["time_min"] > base["time_min"]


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
    assert data["estimate"]["weight_g"] > 0 and data["estimate"]["assumptions"]["material"] == "PLA"
    assert check(trimesh.Trimesh(vertices=[[0, 0, 0], [1, 0, 0], [0, 1, 0]], faces=[[0, 1, 2]], process=False)).to_dict()["estimate"] is None


def test_vase_presets_have_a_believable_estimate():
    gen = registry.get("vase")
    presets = json.loads((registry.GENERATORS_DIR / "vase" / "presets.json").read_text())
    for name, values in list(presets.items())[:4]:
        mesh = gen.build(gen.Params(**values))
        est = estimate(mesh, active_printer())
        assert 0 < est["weight_g"] <= mesh.volume / 1000 * 1.24 + 0.1, name
        assert est["time_min"] > 0, name


def test_format_duration():
    assert format_duration(45) == "45 min" and format_duration(125) == "2 h 05 min" and format_duration(60) == "1 h 00 min"


def test_the_views_image_still_draws_with_the_estimate_rows():
    png = render_collage(_cube(), title="Cube", report=check(_cube()))
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
