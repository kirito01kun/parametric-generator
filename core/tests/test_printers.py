import json
import subprocess
import sys
from pathlib import Path

import pytest

from parametric_generator import printers as pr
from parametric_generator.build_volume import BUILD_VOLUMES_MM, DEFAULT_VOLUME, SAFETY_MARGIN_MM, safe_size

ROOT = Path(__file__).resolve().parents[2]


def _profile(**over):
    p = {
        "name": "Test", "nozzle_mm": 0.4, "layer_height_mm": 0.2, "material": "PLA", "safety_margin_mm": 5,
        "default_volume": "wide", "build_volumes": {"wide": [180, 150, 100], "tall": [100, 150, 180]},
    }
    p.update(over)
    return p


def _write(tmp_path, printers=None, **top):
    data = {"active": "t", "materials": {"PLA": {"density_g_cm3": 1.24}}, "printers": printers or {"t": _profile()}}
    data.update(top)
    f = tmp_path / "printers.json"
    f.write_text(json.dumps(data), encoding="utf-8")
    return f


def _problem(tmp_path, match, **kw):
    with pytest.raises(pr.PrinterProfileError, match=match):
        pr.load_file(_write(tmp_path, **kw))


def test_the_shipped_profile_is_the_a1_mini_with_the_two_print_boxes():
    p = pr.active_printer()
    assert p.id == "bambu-a1-mini"
    # the two print boxes; models may come within 2.5 mm of every side (0014): 175 x 145 x 95 wide, 95 x 145 x 175 tall
    assert p.build_volumes["wide"] == (180, 150, 100) and p.build_volumes["tall"] == (100, 150, 180)
    assert (SAFETY_MARGIN_MM, DEFAULT_VOLUME) == (2.5, "wide")
    assert safe_size("wide") == (175, 145, 95) and safe_size("tall") == (95, 145, 175)
    assert set(BUILD_VOLUMES_MM) == {"wide", "tall"}
    assert (p.nozzle_mm, p.layer_height_mm, p.material) == (0.4, 0.2, "Bambu PLA Basic")


def test_the_generic_profile_is_still_in_the_file_for_anyone_who_wants_it():
    generic = pr.all_printers()["generic-180x150x100"]
    assert set(generic.build_volumes) == {"wide", "tall"} and generic.material == "PLA"


def test_the_a1_mini_speeds_come_from_bambus_own_defaults_and_the_fit():
    s = pr.active_printer().print_settings
    assert (s.perimeters, s.infill_percent, s.top_bottom_layers) == (2, 15, 4)  # 2 walls, 15 %, (5 top + 3 bottom) / 2
    assert s.min_layer_time_s == 6 and s.first_layer_flow_mm3_s == 6.6 and s.max_flow_mm3_s <= 21  # PLA Basic limit


def test_a_good_file_loads_and_adds_the_id(tmp_path):
    f = pr.load_file(_write(tmp_path))
    assert f.printers["t"].id == "t" and f.printers["t"].safe_size("tall") == (90, 140, 170)


def test_an_extra_volume_needs_no_code(tmp_path):
    p = _profile(build_volumes={"wide": [220, 220, 250], "tall": [120, 120, 250], "cube": [200, 200, 200]})
    printer = pr.load_file(_write(tmp_path, printers={"t": p})).printers["t"]
    assert printer.safe_size("cube") == (190, 190, 190)


def test_the_margin_comes_from_the_profile(tmp_path):
    printer = pr.load_file(_write(tmp_path, printers={"t": _profile(safety_margin_mm=10)})).printers["t"]
    assert printer.safe_size("wide") == (160, 130, 80)


def test_messages_name_the_file_the_profile_and_the_field(tmp_path):
    _problem(tmp_path, r"printers\.t\.nozzle_mm", printers={"t": _profile(nozzle_mm=0)})
    _problem(tmp_path, r"printers\.t\.build_volumes\.wide\.0", printers={"t": _profile(build_volumes={"wide": [-1, 150, 100], "tall": [1, 1, 1]})})


def test_the_message_starts_with_the_file_path(tmp_path):
    f = _write(tmp_path, printers={"t": _profile(nozzle_mm=0)})
    with pytest.raises(pr.PrinterProfileError) as err:
        pr.load_file(f)
    assert str(err.value).startswith(f"Printer profiles file {f} has a problem:")


def test_wide_and_tall_must_exist(tmp_path):
    _problem(tmp_path, "missing: tall", printers={"t": _profile(build_volumes={"wide": [180, 150, 100]})})


def test_the_default_volume_must_exist(tmp_path):
    _problem(tmp_path, "default_volume 'cube'", printers={"t": _profile(default_volume="cube")})


def test_a_layer_cannot_be_taller_than_the_nozzle(tmp_path):
    _problem(tmp_path, "layer_height_mm .* larger than nozzle_mm", printers={"t": _profile(layer_height_mm=0.5)})


def test_a_margin_that_eats_the_box_is_refused(tmp_path):
    _problem(tmp_path, "leaves no room", printers={"t": _profile(safety_margin_mm=50)})


def test_volume_names_are_restricted(tmp_path):
    _problem(tmp_path, "not allowed", printers={"t": _profile(build_volumes={"wide": [180, 150, 100], "tall": [100, 150, 180], "Big Box": [1, 1, 1]})})


def test_unknown_material_and_active_printer_are_named(tmp_path):
    _problem(tmp_path, "unknown material 'wood'", printers={"t": _profile(material="wood")})
    _problem(tmp_path, "active printer 'nope'", active="nope")


def test_a_misspelled_field_is_not_ignored(tmp_path):
    _problem(tmp_path, "nozle_mm|Extra inputs", printers={"t": _profile(nozle_mm=0.4)})


def test_broken_json_and_missing_file_are_readable(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{ nope", encoding="utf-8")
    with pytest.raises(pr.PrinterProfileError, match="not valid JSON"):
        pr.load_file(bad)
    with pytest.raises(pr.PrinterProfileError, match="not found"):
        pr.load_file(tmp_path / "missing.json")


def test_select_by_id():
    f = pr.load_file(pr.DEFAULT_FILE)
    assert pr.select(f).id == f.active
    with pytest.raises(pr.PrinterProfileError, match="Unknown printer 'x'"):
        pr.select(f, "x")


def test_another_file_and_printer_can_be_chosen_with_environment_variables(tmp_path):
    big = _profile(build_volumes={"wide": [250, 210, 210], "tall": [150, 150, 300]}, safety_margin_mm=4)
    f = _write(tmp_path, printers={"t": _profile(), "big": big})
    code = (
        "import sys; sys.path[:0]=['core','.'];"
        "from parametric_generator.build_volume import safe_size, ENVELOPE_HEIGHT_MM; "
        "from generators.vase.generator import VaseParams; "
        "print(safe_size('wide'), ENVELOPE_HEIGHT_MM, VaseParams.model_json_schema()['properties']['build_volume']['enum'])"
    )
    out = subprocess.run(
        [sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True,
        env={**__import__("os").environ, "PG_PRINTERS_FILE": str(f), "PG_PRINTER": "big"},
    )
    assert out.returncode == 0, out.stderr
    assert "(242.0, 202.0, 202.0) 292.0" in out.stdout


def test_a_broken_file_stops_the_start_with_a_clear_message(tmp_path):
    f = _write(tmp_path, printers={"t": _profile(nozzle_mm=0)})
    out = subprocess.run(
        [sys.executable, "cli/main.py", "list"], cwd=ROOT, capture_output=True, text=True,
        env={**__import__("os").environ, "PG_PRINTERS_FILE": str(f)},
    )
    assert out.returncode != 0 and "nozzle_mm" in out.stderr and str(f) in out.stderr


def test_print_settings_have_defaults_and_are_checked(tmp_path):
    printer = pr.load_file(_write(tmp_path)).printers["t"]
    assert printer.print_settings.infill_percent == 15 and printer.filament_cost_per_kg is None
    _problem(tmp_path, r"print_settings\.infill_percent", printers={"t": _profile(print_settings={"infill_percent": 150})})
    _problem(tmp_path, "print_settings", printers={"t": _profile(print_settings={"infil": 20})})


# --- settings per generator (docs/decisions/0017) --------------------------------------------------------

def _printer_with(generator_settings):
    base = pr.active_printer()
    return pr.Printer.model_validate({**base.model_dump(), "generator_settings": generator_settings})


def test_a_generators_own_settings_replace_only_what_they_name():
    printer = _printer_with({"cutter": {"max_flow_mm3_s": 9.5, "turn_penalty_s": 0.2}})
    own = printer.print_settings_for("cutter")
    assert (own.max_flow_mm3_s, own.turn_penalty_s) == (9.5, 0.2)
    assert own.perimeters == printer.print_settings.perimeters and own.min_layer_time_s == printer.print_settings.min_layer_time_s
    assert printer.print_settings_for("vase") == printer.print_settings and printer.print_settings_for(None) == printer.print_settings


def test_settings_for_a_generator_must_be_real_print_settings():
    import pytest

    with pytest.raises(ValueError, match="generator_settings for 'cutter'"):
        _printer_with({"cutter": {"max_flo_mm3_s": 9.5}})
    with pytest.raises(ValueError, match="generator_settings for 'cutter'"):
        _printer_with({"cutter": {"max_flow_mm3_s": -3}})
