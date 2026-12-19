from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def test_lists_the_vase():
    res = client.get("/api/generators")
    assert res.status_code == 200
    assert {"id": "vase", "name": "Vase Maker", "version": "0.1.0"} in res.json()


def test_schema_has_parameters_with_limits():
    props = client.get("/api/generators/vase/schema").json()["properties"]
    assert props["height_mm"]["minimum"] == 40 and props["height_mm"]["maximum"] == 250


def test_presets():
    assert "twisted-tulip" in client.get("/api/generators/vase/presets").json()


def test_unknown_generator_is_404():
    assert client.get("/api/generators/nope/schema").status_code == 404
