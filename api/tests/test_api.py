from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def test_lists_the_vase():
    res = client.get("/api/generators")
    assert res.status_code == 200
    assert {"id": "vase", "name": "Vase Maker", "version": "0.5.0"} in res.json()


def test_schema_has_parameters_with_limits():
    props = client.get("/api/generators/vase/schema").json()["properties"]
    assert props["height_mm"]["minimum"] == 40 and props["height_mm"]["maximum"] == 175  # tall is the default: 175 mm high


def test_schema_limits_follow_the_build_volume():
    def limits(volume):
        props = client.get(f"/api/generators/vase/schema?build_volume={volume}").json()["properties"]
        return props["height_mm"]["maximum"], props["base_radius_mm"]["maximum"], props["neck_radius_mm"]["maximum"]

    assert limits("tall") == (175, 47.5, 47.5)  # 95 mm wide
    assert limits("wide") == (95, 72.5, 72.5)  # 145 mm deep


def test_schema_limits_the_radius_of_every_profile_point_to_the_build_volume():
    def point_max(volume):
        prop = client.get(f"/api/generators/vase/schema?build_volume={volume}").json()["properties"]["profile_points"]
        return prop["items"]["prefixItems"][1]["maximum"], max(r for _, r in prop["default"])

    assert point_max("tall") == (47.5, 41.5)
    assert point_max("wide")[0] == 72.5


def test_preview_builds_a_custom_profile():
    points = [[0, 30], [0.3, 40], [0.7, 25], [1, 30]]
    res = client.post("/api/generators/vase/preview", json={"profile": "custom", "profile_points": points})
    assert res.status_code == 200
    res = client.post("/api/generators/vase/preview", json={"profile": "custom", "profile_points": points[:3]})
    assert res.status_code == 422


def test_preset_picture_is_a_png():
    res = client.get("/api/generators/vase/presets/twisted-tulip/image")
    assert res.status_code == 200
    assert res.headers["content-type"] == "image/png"
    assert res.content[:8] == b"\x89PNG\r\n\x1a\n"


def test_every_preset_has_a_picture_the_api_can_serve():
    for name in client.get("/api/generators/vase/presets").json():
        assert client.get(f"/api/generators/vase/presets/{name}/image").status_code == 200, name


def test_picture_of_an_unknown_preset_is_404_and_cannot_reach_other_files():
    assert client.get("/api/generators/vase/presets/nope/image").status_code == 404
    assert client.get("/api/generators/vase/presets/..%2Fmanifest/image").status_code == 404
    assert client.get("/api/generators/vase/presets/manifest/image").status_code == 404
    assert client.get("/api/generators/nope/presets/classic/image").status_code == 404


def test_schema_offers_every_build_volume_and_defaults_to_tall():
    prop = client.get("/api/generators/vase/schema").json()["properties"]["build_volume"]
    assert set(prop["enum"]) == {"tall", "wide"} and prop["default"] == "tall"  # the choices follow config/printers.json
    assert "100 \u00d7 150 \u00d7 180" in prop["description"] and "180 \u00d7 150 \u00d7 100" in prop["description"]


def test_schema_with_an_unknown_build_volume_is_422():
    assert client.get("/api/generators/vase/schema?build_volume=huge").status_code == 422


def test_presets():
    assert "twisted-tulip" in client.get("/api/generators/vase/presets").json()


def test_unknown_generator_is_404():
    assert client.get("/api/generators/nope/schema").status_code == 404


def _read_preview(res):
    import struct

    import numpy as np

    n, m = struct.unpack_from("<II", res.content, 0)
    assert len(res.content) == 8 + n * 12 + m * 12
    verts = np.frombuffer(res.content, dtype="<f4", count=n * 3, offset=8).reshape(n, 3)
    faces = np.frombuffer(res.content, dtype="<u4", count=m * 3, offset=8 + n * 12).reshape(m, 3)
    return verts, faces


def test_preview_returns_a_binary_mesh_sitting_on_the_bed():
    res = client.post("/api/generators/vase/preview", json={})
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/octet-stream"
    verts, faces = _read_preview(res)
    assert len(faces) > 100 and faces.max() < len(verts)
    assert abs(verts[:, 2].min()) < 0.01
    assert verts[:, 2].max() <= 90.01


def test_preview_uses_the_given_parameters():
    tall = _read_preview(client.post("/api/generators/vase/preview", json={"height_mm": 90}))[0]
    short = _read_preview(client.post("/api/generators/vase/preview", json={"height_mm": 50}))[0]
    assert abs(tall[:, 2].max() - 90) < 0.01 and abs(short[:, 2].max() - 50) < 0.01


def test_preview_says_which_print_box_it_used():
    assert client.post("/api/generators/vase/preview", json={}).headers["x-print-box-mm"] == "100,150,180"
    wide = client.post("/api/generators/vase/preview", json={"build_volume": "wide"})
    assert wide.headers["x-print-box-mm"] == "180,150,100"


def test_preview_checks_the_size_against_the_chosen_build_volume():
    tall_vase = {"height_mm": 150, "base_radius_mm": 30, "neck_radius_mm": 25}
    assert client.post("/api/generators/vase/preview", json=tall_vase).status_code == 200
    res = client.post("/api/generators/vase/preview", json={**tall_vase, "build_volume": "wide"})
    assert res.status_code == 422 and "Too tall" in res.json()["detail"]
    broad_vase = {"height_mm": 60, "base_radius_mm": 60, "neck_radius_mm": 50}
    assert client.post("/api/generators/vase/preview", json={**broad_vase, "build_volume": "wide"}).status_code == 200
    res = client.post("/api/generators/vase/preview", json=broad_vase)
    assert res.status_code == 422 and "Too wide" in res.json()["detail"]


def test_preview_lowers_the_resolution():
    from api.preview import PREVIEW_CAPS
    from generators.vase.generator import GENERATOR

    res = client.post("/api/generators/vase/preview", json={"segments": 360, "rings": 400})
    _, faces = _read_preview(res)
    capped = GENERATOR.build(GENERATOR.Params(**PREVIEW_CAPS))
    assert len(faces) == len(capped.faces)


def test_preview_rejects_a_value_outside_its_limits():
    res = client.post("/api/generators/vase/preview", json={"height_mm": 500})
    assert res.status_code == 422
    assert "height_mm" in res.json()["detail"]


def test_preview_explains_settings_that_do_not_fit():
    res = client.post("/api/generators/vase/preview", json={"base_radius_mm": 45, "bulge_mm": 30})
    assert res.status_code == 422
    assert "Too wide" in res.json()["detail"]


def test_preview_of_an_unknown_generator_is_404():
    assert client.post("/api/generators/nope/preview", json={}).status_code == 404


def test_printer_endpoint_describes_the_active_profile():
    body = client.get("/api/printer").json()
    assert body["id"] == "bambu-a1-mini" and body["material"] == "Bambu PLA Basic" and body["nozzle_mm"] == 0.4
    assert body["volumes"]["wide"]["print_box_mm"] == [180, 150, 100]
    assert body["volumes"]["tall"]["safe_size_mm"] == [95, 145, 175]
    assert body["volumes"]["wide"]["safe_size_mm"] == [175, 145, 95]
    assert set(body["volumes"]) == {"wide", "tall"} and body["safety_margin_mm"] == 2.5
    assert body["default_volume"] == "wide" and body["material_density_g_cm3"] == 1.26
    assert body["print_settings"]["min_layer_time_s"] == 6


def test_printers_endpoint_lists_profiles_and_the_active_one():
    body = client.get("/api/printers").json()
    assert body["active"] == "bambu-a1-mini"
    assert [p["id"] for p in body["printers"]] == ["bambu-a1-mini", "generic-180x150x100"]


# saved designs (M14) ----------------------------------------------------------------------

def _designs(tmp_path, monkeypatch):
    monkeypatch.setenv("PG_DESIGNS_DIR", str(tmp_path / "designs"))
    return "/api/generators/vase/designs"


def test_designs_start_empty_and_can_be_saved_renamed_replaced_and_deleted(tmp_path, monkeypatch):
    url = _designs(tmp_path, monkeypatch)
    assert client.get(url).json() == []
    made = client.post(url, json={"name": "My vase", "values": {"height_mm": 120, "profile": "amphora"}})
    assert made.status_code == 201 and made.json()["id"] == "my-vase"
    assert [x["name"] for x in client.get(url).json()] == ["My vase"]
    renamed = client.put(f"{url}/my-vase", json={"name": "Renamed"}).json()
    assert renamed["name"] == "Renamed" and renamed["values"]["height_mm"] == 120
    replaced = client.put(f"{url}/my-vase", json={"values": {"height_mm": 100}}).json()
    assert replaced["values"]["height_mm"] == 100
    assert client.delete(f"{url}/my-vase").status_code == 204
    assert client.get(url).json() == []


def test_design_errors_have_clear_statuses(tmp_path, monkeypatch):
    url = _designs(tmp_path, monkeypatch)
    assert client.post(url, json={"name": "", "values": {}}).status_code == 422
    refused = client.post(url, json={"name": "Too tall", "values": {"height_mm": 99999}})
    assert refused.status_code == 422 and "height_mm" in refused.json()["detail"]
    assert client.put(f"{url}/nope", json={"name": "x"}).status_code == 404
    assert client.delete(f"{url}/nope").status_code == 404
    assert client.get("/api/generators/nope/designs").status_code == 404
    assert client.put(f"{url}/nope", json={}).status_code in (404, 422)
