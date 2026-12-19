"""Every generator must keep its models inside the safe size (print box minus margins)."""
import json

import pytest

from parametric_generator import registry
from parametric_generator.validate import SAFE_MAX_SIZE_MM, has_errors, validate


def _presets(generator_id):
    path = registry.GENERATORS_DIR / generator_id / "presets.json"
    return json.loads(path.read_text()) if path.is_file() else {}


CASES = [(g, name) for g in registry.available() for name in ["<defaults>", *_presets(g)]]


@pytest.mark.parametrize("generator_id,preset", CASES)
def test_defaults_and_presets_fit_the_safe_size(generator_id, preset):
    gen = registry.get(generator_id)
    values = {} if preset == "<defaults>" else _presets(generator_id)[preset]
    mesh = gen.build(gen.Params(**values))
    size = mesh.bounds[1] - mesh.bounds[0]
    assert all(s <= limit for s, limit in zip(size, SAFE_MAX_SIZE_MM)), size
    assert not has_errors(validate(mesh))
