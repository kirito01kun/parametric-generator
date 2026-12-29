from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def test_the_library_lists_its_shapes_with_categories():
    body = client.get("/api/generators/cookie_cutter/library").json()
    ids = {e["id"] for e in body["entries"]}
    assert {"heart", "cat-head", "star-5"} <= ids and len(ids) >= 30
    assert set(body["categories"]) == {e["category"] for e in body["entries"]}
    assert set(body["entries"][0]) == {"id", "name", "category", "tags"}


def test_a_shape_picture_is_an_svg_and_unknown_ones_are_404():
    res = client.get("/api/generators/cookie_cutter/library/heart/image")
    assert res.status_code == 200 and res.headers["content-type"] == "image/svg+xml" and res.content.startswith(b"<svg")
    assert client.get("/api/generators/cookie_cutter/library/nope/image").status_code == 404


def test_a_generator_without_a_library_has_no_library_routes():
    assert client.get("/api/generators/vase/library").status_code == 404
    assert client.get("/api/generators/vase/library/heart/image").status_code == 404


def test_the_schema_marks_the_shape_for_the_browser():
    shape = client.get("/api/generators/cookie_cutter/schema").json()["properties"]["shape"]
    assert shape["widget"] == "library" and shape["default"] == "heart" and "cat-head" in shape["enum"]


def test_the_cutters_check_uses_its_own_limits_and_leaves_out_vase_advice():
    body = client.post("/api/generators/cookie_cutter/check", json={"shape": "cat-head"}).json()
    assert body["ok"] and body["issues"] == [] and body["check_options"] == {"min_wall_mm": 0.48}
    assert {a["code"] for a in body["advice"]} == {"supports"}
    vase = client.post("/api/generators/vase/check", json={"segments": 48, "rings": 30}).json()
    assert vase["check_options"] == {} and "vase_mode" in {a["code"] for a in vase["advice"]}


def test_a_cutter_too_big_for_the_box_is_refused_with_the_largest_size():
    res = client.post("/api/generators/cookie_cutter/check", json={"shape": "square", "size_mm": 160})
    assert res.status_code == 422 and "largest size for this shape" in res.json()["detail"]


def test_the_stl_download_works_for_a_cutter():
    res = client.post("/api/generators/cookie_cutter/export/stl", json={"shape": "star-5", "size_mm": 50})
    assert res.status_code == 200 and res.headers["content-disposition"].startswith('attachment; filename="cookie_cutter-')
