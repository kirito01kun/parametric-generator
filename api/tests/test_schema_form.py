"""The web form is built only from the JSON Schema, so every generator's schema must be renderable."""
import pytest
from fastapi.testclient import TestClient

from api.main import app
from parametric_generator import registry

client = TestClient(app)


@pytest.mark.parametrize("generator_id", registry.available())
def test_schema_can_be_rendered_as_a_form(generator_id):
    props = client.get(f"/api/generators/{generator_id}/schema").json()["properties"]
    assert props, "a generator needs at least one parameter"
    for key, prop in props.items():
        where = f"{generator_id}.{key}"
        assert "default" in prop, f"{where}: missing default"
        assert prop.get("description"), f"{where}: missing description (shown under the control)"
        if "enum" in prop:
            assert all(isinstance(o, str) for o in prop["enum"]), f"{where}: enum must be strings"
            assert prop["default"] in prop["enum"], where
        elif prop["type"] in ("number", "integer"):
            assert "minimum" in prop and "maximum" in prop, f"{where}: sliders need minimum and maximum"
            assert prop["minimum"] <= prop["default"] <= prop["maximum"], f"{where}: default out of range"
        elif prop["type"] == "array":
            assert prop.get("widget") == "profile_curve", f"{where}: only the profile curve editor is supported"
            point = prop["items"]["prefixItems"]
            assert len(point) == 2 and all("minimum" in p and "maximum" in p for p in point), where
            assert prop["minItems"] <= len(prop["default"]) <= prop["maxItems"], where
            for t, r in prop["default"]:
                assert point[0]["minimum"] <= t <= point[0]["maximum"] and point[1]["minimum"] <= r <= point[1]["maximum"]
        else:
            assert prop["type"] == "boolean", f"{where}: unsupported type {prop['type']}"
