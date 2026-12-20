import json

import pytest

from parametric_generator import designs as d
from parametric_generator import registry


@pytest.fixture(autouse=True)
def folder(tmp_path, monkeypatch):
    monkeypatch.setenv("PG_DESIGNS_DIR", str(tmp_path / "designs"))
    return tmp_path / "designs"


@pytest.fixture
def vase():
    return registry.get("vase")


VALUES = {"profile": "amphora", "height_mm": 120, "wall_mm": 1.6, "ribs": 8, "unknown_setting": 1}


def test_a_saved_design_is_a_small_readable_file(vase, folder):
    design = d.create_design(vase, "  Tall   blue vase ", VALUES)
    assert design["id"] == "tall-blue-vase" and design["name"] == "Tall blue vase"
    assert design["generator_version"] == vase.version and design["outdated"] is False
    data = json.loads((folder / "vase" / "tall-blue-vase.json").read_text(encoding="utf-8"))
    assert data["generator"] == "vase" and data["values"]["height_mm"] == 120
    assert "unknown_setting" not in data["values"]  # only the generator's own settings are kept


def test_listing_gives_every_design_by_name(vase):
    d.create_design(vase, "Zebra", {"height_mm": 100})
    d.create_design(vase, "apple", {"height_mm": 90})
    assert [x["name"] for x in d.list_designs(vase)] == ["apple", "Zebra"]


def test_saving_twice_under_one_name_keeps_both(vase):
    a = d.create_design(vase, "Same", {"height_mm": 90})
    b = d.create_design(vase, "Same", {"height_mm": 100})
    assert (a["id"], b["id"]) == ("same", "same-2")
    assert d.get_design(vase, "same")["values"]["height_mm"] == 90


def test_names_with_odd_characters_make_safe_ids(vase):
    assert d.create_design(vase, "Vase / ../../etc é ☺", {})["id"] == "vase-etc-e"
    assert d.create_design(vase, "☺☺", {})["id"] == "design"


@pytest.mark.parametrize("name", ["", "   ", None, 5, "x" * 61, "bad\x00name", "tab\u202ename"])
def test_bad_names_are_refused(vase, name):
    with pytest.raises(d.DesignError):
        d.create_design(vase, name, {})


def test_settings_the_generator_refuses_are_not_saved_and_say_why(vase, folder):
    with pytest.raises(d.DesignError, match="height_mm"):
        d.create_design(vase, "Too tall", {"height_mm": 99999})
    with pytest.raises(d.DesignError, match="object"):
        d.create_design(vase, "Not settings", [1, 2])
    assert d.list_designs(vase) == []


def test_rename_keeps_the_id_and_the_settings(vase):
    made = d.create_design(vase, "First name", {"height_mm": 90})
    changed = d.update_design(vase, made["id"], name="Second name")
    assert changed["id"] == made["id"] and changed["name"] == "Second name" and changed["values"]["height_mm"] == 90


def test_replacing_settings_records_the_current_version(vase, folder):
    made = d.create_design(vase, "Old", {"height_mm": 90})
    path = folder / "vase" / "old.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["generator_version"] = "0.1.0"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert d.get_design(vase, made["id"])["outdated"] is True
    fresh = d.update_design(vase, made["id"], values={"height_mm": 100})
    assert fresh["values"]["height_mm"] == 100 and fresh["outdated"] is False and fresh["generator_version"] == vase.version


def test_an_update_needs_something_to_change(vase):
    made = d.create_design(vase, "X", {})
    with pytest.raises(d.DesignError, match="Nothing to change"):
        d.update_design(vase, made["id"])


def test_delete_and_missing_designs(vase):
    made = d.create_design(vase, "Gone", {})
    d.delete_design(vase, made["id"])
    assert d.list_designs(vase) == []
    for call in (lambda: d.delete_design(vase, "gone"), lambda: d.get_design(vase, "gone"), lambda: d.update_design(vase, "gone", name="x")):
        with pytest.raises(d.DesignNotFound):
            call()


@pytest.mark.parametrize("bad_id", ["../x", "a/b", "A", "", ".hidden", "x" * 80, "a.json"])
def test_an_id_cannot_reach_outside_the_folder(vase, bad_id):
    with pytest.raises(d.DesignNotFound):
        d.get_design(vase, bad_id)
    with pytest.raises(d.DesignNotFound):
        d.delete_design(vase, bad_id)


def test_a_damaged_or_foreign_file_is_skipped_not_fatal(vase, folder):
    d.create_design(vase, "Good", {})
    (folder / "vase" / "broken.json").write_text("{ nope", encoding="utf-8")
    (folder / "vase" / "wrong-shape.json").write_text(json.dumps({"name": 5}), encoding="utf-8")
    (folder / "vase" / "Bad Name.json").write_text(json.dumps({"name": "x", "values": {}}), encoding="utf-8")
    assert [x["id"] for x in d.list_designs(vase)] == ["good"]


def test_the_limit_per_generator(vase, monkeypatch):
    monkeypatch.setattr(d, "MAX_PER_GENERATOR", 2)
    d.create_design(vase, "a", {})
    d.create_design(vase, "b", {})
    with pytest.raises(d.DesignError, match="already 2 designs"):
        d.create_design(vase, "c", {})


def test_a_saved_design_builds_the_same_model_as_its_settings(vase):
    made = d.create_design(vase, "Round trip", VALUES)
    mesh_a = vase.build(vase.Params(**made["values"]))
    mesh_b = vase.build(vase.Params(**{k: v for k, v in VALUES.items() if k != "unknown_setting"}))
    assert abs(mesh_a.volume - mesh_b.volume) < 1e-6 and (mesh_a.vertices == mesh_b.vertices).all()
