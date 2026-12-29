import csv
import zipfile

import pytest
import trimesh

from generators.cookie_cutter.generator import GENERATOR
from parametric_generator import registry
from parametric_generator.packs import build_pack, zip_pack


def test_a_pack_has_a_file_per_shape_and_size_a_listing_and_a_guide(tmp_path):
    out = tmp_path / "pack"
    summary = build_pack(GENERATOR, ["heart", "star-5"], [50, 70], out, images=True)
    assert summary["files"] == 4 and summary["shapes"] == 2 and summary["skipped"] == [] and summary["license_included"] is False
    assert sorted(p.name for p in (out / "stl").iterdir()) == ["heart-50mm.stl", "heart-70mm.stl", "star-5-50mm.stl", "star-5-70mm.stl"]
    assert sorted(p.name for p in (out / "views").iterdir()) == ["heart.png", "star-5.png"]  # one picture per shape
    rows = list(csv.DictReader((out / "listing.csv").open(encoding="utf-8")))
    assert len(rows) == 4 and {r["checks"] for r in rows} == {"Passed"}
    heart50 = next(r for r in rows if r["id"] == "heart" and r["size_mm"] == "50")
    assert float(heart50["width_mm"]) == pytest.approx(50 + 10.4, abs=0.5) and float(heart50["weight_g"]) > 0 and heart50["license"]
    mesh = trimesh.load(out / "stl" / "heart-50mm.stl")
    assert mesh.is_watertight and mesh.bounds[1][2] == pytest.approx(16.0)
    guide = (out / "README.txt").read_text()
    assert "Food contact" in guide and "Licence: none included" in guide


def test_a_size_that_does_not_fit_is_left_out_and_named(tmp_path):
    summary = build_pack(GENERATOR, ["square"], [70, 160], tmp_path / "p")
    assert summary["files"] == 1 and len(summary["skipped"]) == 1 and "square at 160 mm" in summary["skipped"][0]


def test_a_licence_file_is_copied_in_and_the_zip_is_repeatable(tmp_path):
    licence = tmp_path / "pack-license.txt"
    licence.write_text("Personal use only. Example text.\n", encoding="utf-8")
    out = tmp_path / "pack"
    build_pack(GENERATOR, ["circle"], [50], out, license_file=licence)
    assert (out / "LICENSE.txt").read_text() == "Personal use only. Example text.\n" and "See LICENSE.txt" in (out / "README.txt").read_text()
    a, b = zip_pack(out, tmp_path / "a.zip"), zip_pack(out, tmp_path / "b.zip")
    assert a.read_bytes() == b.read_bytes()
    with zipfile.ZipFile(a) as zf:
        assert "pack/stl/circle-50mm.stl" in zf.namelist() and "pack/listing.csv" in zf.namelist()


def test_a_pack_needs_a_library_known_shapes_and_a_size(tmp_path):
    with pytest.raises(ValueError, match="no library"):
        build_pack(registry.get("vase"), ["x"], [50], tmp_path / "v")
    with pytest.raises(ValueError, match="Unknown shape"):
        build_pack(GENERATOR, ["not-a-shape"], [50], tmp_path / "u")
    with pytest.raises(ValueError, match="at least one size"):
        build_pack(GENERATOR, ["heart"], [], tmp_path / "s")
