import json

import trimesh

from parametric_generator.report import Issue, Report, check
from parametric_generator.export import stl_bytes


def _on_bed(mesh):
    mesh.apply_translation((0, 0, -mesh.bounds[0][2]))
    return mesh


def test_a_solid_cube_passes_with_measurements():
    report = check(_on_bed(trimesh.creation.box(extents=(20, 20, 20))))
    assert report.ok and report.summary() == "Passed"
    m = report.measurements
    assert m["size_mm"] == [20.0, 20.0, 20.0]
    assert m["volume_cm3"] == 8.0
    assert m["triangles"] == 12
    assert m["bed_contact_mm2"] == 400.0
    assert m["min_wall_mm"] > 15


def test_a_thin_plate_is_an_error_with_its_thickness_measured():
    report = check(_on_bed(trimesh.creation.box(extents=(20, 20, 0.3))))
    assert not report.ok
    assert any(i.code == "thin_wall" for i in report.errors)
    assert 0.25 < report.measurements["min_wall_mm"] < 0.35


def test_an_open_mesh_reports_errors_and_no_solid_measurements():
    box = _on_bed(trimesh.creation.box(extents=(20, 20, 20)))
    box.update_faces([i != 0 for i in range(len(box.faces))])
    report = check(box)
    assert not report.ok
    assert report.measurements["volume_cm3"] is None and report.measurements["min_wall_mm"] is None


def test_report_converts_to_json():
    report = check(_on_bed(trimesh.creation.box(extents=(20, 20, 20))))
    data = json.loads(json.dumps(report.to_dict()))
    assert data["ok"] is True and data["issues"] == []


def test_summary_counts_errors_and_warnings():
    issues = [Issue("error", "a", "x"), Issue("error", "b", "y"), Issue("warning", "c", "z")]
    assert Report(issues, {}).summary() == "2 errors, 1 warning"
    assert Report(issues[2:], {}).summary() == "1 warning"


def test_stl_bytes_round_trip():
    import io

    box = _on_bed(trimesh.creation.box(extents=(20, 10, 5)))
    back = trimesh.load(io.BytesIO(stl_bytes(box)), file_type="stl")
    assert back.is_watertight and abs(back.volume - 1000) < 1e-6


# --- per-generator check settings (docs/decisions/0017) --------------------------------------------------

def test_a_generator_can_loosen_a_check_and_the_report_says_so():
    shell = trimesh.creation.annulus(r_min=20, r_max=20.6, height=20)  # a 0.6 mm wall
    shell.apply_translation((0, 0, 10))
    default = check(shell)
    assert any(i.code == "thin_wall" for i in default.issues) and default.check_options == {}
    loosened = check(shell, options={"min_wall_mm": 0.5})
    assert not any(i.code == "thin_wall" for i in loosened.issues)
    assert loosened.check_options == {"min_wall_mm": 0.5} and loosened.to_dict()["check_options"] == {"min_wall_mm": 0.5}


def test_an_unknown_check_option_is_refused():
    import pytest

    with pytest.raises(ValueError, match="Unknown check option"):
        check(trimesh.creation.box((10, 10, 10)), options={"min_wal_mm": 0.5})
