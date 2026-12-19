import io
import re

import pytest
import trimesh
from fastapi.testclient import TestClient
from pydantic import BaseModel

import api.main as api_main
from parametric_generator.contract import Generator

client = TestClient(api_main.app)
FAST = {"segments": 48, "rings": 30}  # keeps the tests quick


def test_check_returns_a_report_with_measurements():
    res = client.post("/api/generators/vase/check", json=FAST)
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True and body["summary"] == "Passed"
    assert set(body["measurements"]) >= {"size_mm", "volume_cm3", "triangles", "min_wall_mm", "bed_contact_mm2"}


def test_check_explains_settings_that_cannot_be_built():
    res = client.post("/api/generators/vase/check", json={"height_mm": 500})
    assert res.status_code == 422 and "height_mm" in res.json()["detail"]


def test_stl_download_is_a_watertight_model_with_a_stable_name():
    first = client.post("/api/generators/vase/export/stl", json=FAST)
    again = client.post("/api/generators/vase/export/stl", json=FAST)
    other = client.post("/api/generators/vase/export/stl", json={**FAST, "ribs": 5})
    assert first.status_code == 200
    name = re.search(r'filename="([^"]+)"', first.headers["content-disposition"]).group(1)
    assert re.fullmatch(r"vase-[0-9a-f]{8}\.stl", name)
    assert again.headers["content-disposition"] == first.headers["content-disposition"]
    assert other.headers["content-disposition"] != first.headers["content-disposition"]
    mesh = trimesh.load(io.BytesIO(first.content), file_type="stl")
    assert mesh.is_watertight and mesh.volume > 0
    report = client.post("/api/generators/vase/check", json=FAST).json()
    assert mesh.volume / 1000 == pytest.approx(report["measurements"]["volume_cm3"], rel=0.02)


def test_export_is_refused_when_a_check_finds_an_error(monkeypatch):
    class BrokenParams(BaseModel):
        size: int = 1

    class Broken(Generator):
        id, name, version, Params = "broken", "Broken", "0.0.1", BrokenParams

        def build(self, params):
            box = trimesh.creation.box(extents=(20, 20, 20))
            box.apply_translation((0, 0, 10))
            box.update_faces([i != 0 for i in range(len(box.faces))])  # a hole
            return box

    monkeypatch.setattr(api_main.registry, "get", lambda generator_id: Broken())
    res = client.post("/api/generators/broken/export/stl", json={})
    assert res.status_code == 422 and res.json()["detail"].startswith("Export blocked")
    # the report itself still comes back, so the panel can show what is wrong
    assert client.post("/api/generators/broken/check", json={}).json()["ok"] is False


def test_views_image_is_a_png_download():
    res = client.post("/api/generators/vase/export/collage", json=FAST)
    assert res.status_code == 200 and res.headers["content-type"] == "image/png"
    assert res.content[:8] == b"\x89PNG\r\n\x1a\n"
    assert re.search(r'filename="vase-[0-9a-f]{8}-views\.png"', res.headers["content-disposition"])


@pytest.mark.parametrize("path", ["check", "export/stl", "export/collage"])
def test_unknown_generator_is_404(path):
    assert client.post(f"/api/generators/nope/{path}", json={}).status_code == 404
