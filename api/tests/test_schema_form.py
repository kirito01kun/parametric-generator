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
        else:
            assert prop["type"] == "boolean", f"{where}: unsupported type {prop['type']}"
