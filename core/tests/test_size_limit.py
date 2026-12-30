"""Every generator must keep its models inside the safe size (print box minus margins)."""
import json

import pytest

from parametric_generator import registry
from parametric_generator.build_volume import safe_size, volume_name_of
from parametric_generator.validate import has_errors, validate


def _presets(generator_id):
    path = registry.GENERATORS_DIR / generator_id / "presets.json"
    return json.loads(path.read_text()) if path.is_file() else {}


CASES = [(g, name) for g in registry.available() for name in ["<defaults>", *_presets(g)]]


@pytest.mark.parametrize("generator_id,preset", CASES)
def test_defaults_and_presets_fit_the_safe_size(generator_id, preset):
    gen = registry.get(generator_id)
    values = {} if preset == "<defaults>" else _presets(generator_id)[preset]
    params = gen.Params(**values)
    limit = safe_size(volume_name_of(params))  # the print box variant the preset itself selects
    mesh = gen.build(params)
    # Each closed shell on its own: a pot and its lid may be wider together than the box (docs/decisions/0015).
    for part in mesh.split(only_watertight=False) if mesh.body_count > 1 else [mesh]:
        size = part.bounds[1] - part.bounds[0]
        assert all(s <= m for s, m in zip(size, limit)), (size, limit)
    assert not has_errors(validate(mesh, build_volume=limit))
