import io
import json

import numpy as np
import pytest
from PIL import Image

from parametric_generator import registry
from parametric_generator.collage import THUMB_H, THUMB_W, render_thumbnail
from parametric_generator.gallery import (
    MANIFEST, gallery_dir, load_presets, preset_digest, render_gallery, stale_presets,
)


@pytest.mark.parametrize("generator_id", registry.available())
def test_every_preset_has_a_current_picture(generator_id):
    """If this fails, run: python cli/main.py gallery <generator id>"""
    gen = registry.get(generator_id)
    stale = stale_presets(gen, load_presets(generator_id), gallery_dir(generator_id))
    assert stale == [], f"Out of date: {', '.join(stale)}. Run: python cli/main.py gallery {generator_id}"


def test_thumbnail_is_a_small_png_with_the_model_in_it():
    gen = registry.get("vase")
    png = render_thumbnail(gen.build(gen.Params()))
    image = Image.open(io.BytesIO(png))
    assert image.format == "PNG" and image.size == (THUMB_W, THUMB_H)
    pixels = np.asarray(image.convert("RGB")).reshape(-1, 3)
    assert len({tuple(p) for p in pixels[::97]}) > 20  # not a blank card
    assert len(png) < 150_000


def test_thumbnail_is_the_same_every_time():
    gen = registry.get("vase")
    mesh = gen.build(gen.Params(profile="cylinder", ribs=6))
    assert render_thumbnail(mesh) == render_thumbnail(mesh)


def test_digest_changes_with_the_preset_the_version_and_the_generator():
    vase = registry.get("vase")
    base = preset_digest(vase, {"height_mm": 80})
    assert base == preset_digest(vase, {"height_mm": 80})
    assert base != preset_digest(vase, {"height_mm": 81})
    other = type("G", (), {"id": "vase", "version": "9.9.9"})()
    assert base != preset_digest(other, {"height_mm": 80})


def test_render_gallery_writes_pictures_manifest_and_index_and_finds_stale_ones(tmp_path):
    vase = registry.get("vase")
    presets = {"plain": {}, "tall-one": {"height_mm": 120}}
    assert stale_presets(vase, presets, tmp_path) == ["plain", "tall-one"]  # nothing drawn yet

    assert render_gallery(vase, presets, tmp_path) == ["plain", "tall-one"]
    assert (tmp_path / "plain.png").is_file() and (tmp_path / "tall-one.png").is_file()
    assert json.loads((tmp_path / MANIFEST).read_text())["presets"].keys() == presets.keys()
    index = (tmp_path / "README.md").read_text()
    assert "![plain](plain.png)" in index and "height_mm=120" in index
    assert stale_presets(vase, presets, tmp_path) == []

    changed = {**presets, "tall-one": {"height_mm": 130}}
    assert stale_presets(vase, changed, tmp_path) == ["tall-one"]
    assert render_gallery(vase, changed, tmp_path, only=["tall-one"]) == ["tall-one"]
    assert stale_presets(vase, changed, tmp_path) == []


def test_a_deleted_picture_is_stale(tmp_path):
    vase = registry.get("vase")
    render_gallery(vase, {"plain": {}}, tmp_path)
    (tmp_path / "plain.png").unlink()
    assert stale_presets(vase, {"plain": {}}, tmp_path) == ["plain"]
