import pytest

from generators.vase.generator import VaseParams
from parametric_generator import registry
from parametric_generator.build_volume import (
    BUILD_VOLUMES_MM,
    DEFAULT_VOLUME,
    ENVELOPE_HEIGHT_MM,
    ENVELOPE_XY_MM,
    LIMIT_AXES,
    cap_schema,
    default_volume_of,
    describe,
    print_box,
    safe_size,
    volume_name_of,
)


def test_the_two_variants_swap_height_and_width():
    assert print_box("wide") == (180.0, 150.0, 100.0)
    assert print_box("tall") == (100.0, 150.0, 180.0)


def test_safe_size_leaves_2_5_mm_on_every_side():
    assert safe_size("wide") == (175.0, 145.0, 95.0)
    assert safe_size("tall") == (95.0, 145.0, 175.0)


def test_the_envelope_is_the_loosest_limit_over_all_variants():
    assert ENVELOPE_HEIGHT_MM == 175.0  # tall
    assert ENVELOPE_XY_MM == 145.0  # wide: the shorter of its two floor sides, the widest round shape that fits any variant's floor


def test_unknown_variant_is_named_in_the_error():
    with pytest.raises(KeyError, match="Available: wide, tall"):
        print_box("huge")


def test_describe_is_readable():
    assert describe("tall") == "tall (100 \u00d7 150 \u00d7 180 mm)"


def test_generators_without_the_parameter_use_the_default_variant():
    class Plain:
        pass

    assert volume_name_of(Plain()) == DEFAULT_VOLUME == "wide"
    assert default_volume_of(Plain) == "wide"


def test_the_vase_defaults_to_tall():
    assert volume_name_of(VaseParams()) == "tall"
    assert default_volume_of(VaseParams) == "tall"


def test_every_vase_variant_is_a_known_print_box():
    assert set(VaseParams.model_json_schema()["properties"]["build_volume"]["enum"]) == set(BUILD_VOLUMES_MM)


def test_cap_schema_lowers_maxima_without_changing_the_original():
    schema = {"properties": {
        "h": {"maximum": 170, "default": 160, "limit_axis": "z"},
        "r": {"maximum": 70, "default": 30, "limit_axis": "radius"},
        "d": {"maximum": 140, "limit_axis": "diameter"},
        "x": {"maximum": 170, "limit_axis": "x"},
        "y": {"maximum": 140, "limit_axis": "y"},
        "free": {"maximum": 500},
    }}
    capped = cap_schema(schema, "tall")["properties"]
    assert (capped["h"]["maximum"], capped["h"]["default"]) == (170, 160)  # tall allows 175, the schema asked for less
    assert capped["r"]["maximum"] == 47.5 and capped["d"]["maximum"] == 95
    assert capped["x"]["maximum"] == 95 and capped["y"]["maximum"] == 140
    assert capped["free"]["maximum"] == 500
    wide = cap_schema(schema, "wide")["properties"]
    assert (wide["h"]["maximum"], wide["h"]["default"]) == (95, 95)  # default pulled inside the range
    assert schema["properties"]["h"]["maximum"] == 170


def test_an_unknown_limit_axis_is_a_clear_error():
    with pytest.raises(ValueError, match="limit_axis"):
        cap_schema({"properties": {"h": {"maximum": 5, "limit_axis": "w"}}}, "wide")
    assert "z" in LIMIT_AXES


@pytest.mark.parametrize("generator_id", registry.available())
def test_every_declared_limit_axis_is_valid(generator_id):
    schema = registry.get(generator_id).Params.model_json_schema()
    for volume in BUILD_VOLUMES_MM:
        cap_schema(schema, volume)  # raises on an unknown axis
