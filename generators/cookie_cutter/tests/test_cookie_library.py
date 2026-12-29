import csv
import math
from pathlib import Path

import pytest
from shapely.geometry import Point, Polygon, box

from generators.cookie_cutter import library as lib

SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">{}</svg>'


def _svg(tmp_path: Path, body: str, name="shape.svg") -> Path:
    path = tmp_path / name
    path.write_text(SVG.format(body), encoding="utf-8")
    return path


def test_the_library_files_agree_and_every_shape_has_its_provenance():
    entries, problems = lib.read_rows()
    assert problems == [] and len(entries) >= 30
    assert all(e.source and e.author and e.license for e in entries)


def test_every_library_shape_is_a_clean_single_outline_fit_for_a_cutter():
    bad = {sid: lib.outline_problems(lib._raw(sid), 50) for sid in lib.LIBRARY.ids()}
    assert {k: v for k, v in bad.items() if v} == {}


def test_reading_an_svg_follows_curves_and_transforms_and_keeps_the_files_orientation(tmp_path):
    circle = _svg(tmp_path, '<path d="M 10 50 A 40 40 0 1 1 90 50 A 40 40 0 1 1 10 50 Z"/>', "circle.svg")
    poly = lib.read_svg_outline(circle)
    assert poly.area == pytest.approx(math.pi * 40**2, rel=0.005)
    shifted = _svg(tmp_path, '<g transform="translate(5,7)"><path d="M 0 0 L 40 0 L 40 20 L 0 20 Z"/></g>', "shifted.svg")
    assert lib.read_svg_outline(shifted).bounds == pytest.approx((5, 7, 45, 27))
    # y is used as written (no flip): a mark near the TOP of the picture (small y) stays at small y, so the printed cutter is its mirror image
    ell = _svg(tmp_path, '<path d="M 0 0 L 60 0 L 60 10 L 10 10 L 10 40 L 0 40 Z"/>', "ell.svg")
    assert lib.read_svg_outline(ell).contains(Point(5, 30)) and not lib.read_svg_outline(ell).contains(Point(50, 30))


def test_a_path_inside_another_becomes_a_hole_and_separate_paths_become_separate_pieces(tmp_path):
    ring = lib.read_svg_outline(_svg(tmp_path, '<path d="M0 0 H100 V100 H0 Z"/><path d="M30 30 H70 V70 H30 Z"/>', "ring.svg"))
    assert len(ring.interiors) == 1 and any("hole" in p for p in lib.outline_problems(ring))
    two = lib.read_svg_outline(_svg(tmp_path, '<path d="M0 0 H30 V30 H0 Z"/><path d="M60 60 H90 V90 H60 Z"/>', "two.svg"))
    assert any("separate pieces" in p for p in lib.outline_problems(two))


def test_outline_problems_names_what_is_wrong():
    assert lib.outline_problems(Point(0, 0).buffer(50)) == []
    bowtie = Polygon([(0, 0), (10, 10), (10, 0), (0, 10)])
    assert any("crosses itself" in p for p in lib.outline_problems(bowtie))
    assert any("5 times longer" in p for p in lib.outline_problems(box(0, 0, 100, 10)))
    dumbbell = Point(-30, 0).buffer(15).union(Point(30, 0).buffer(15)).union(box(-30, -1, 30, 1))  # two discs on a 2 mm bar
    assert any("thinner than 3 mm" in p for p in lib.outline_problems(dumbbell, 50))


def test_normalize_sets_the_long_side_centres_and_turns_tall_shapes_flat():
    tall = box(10, 20, 30, 80)  # 20 wide, 60 tall
    out = lib.normalize(tall, 90)
    x0, y0, x1, y1 = out.bounds
    assert (x1 - x0) == pytest.approx(90) and (y1 - y0) == pytest.approx(30)
    assert (x0 + x1) / 2 == pytest.approx(0, abs=1e-9) and (y0 + y1) / 2 == pytest.approx(0, abs=1e-9)


def test_the_loader_reports_every_inconsistency(tmp_path):
    shapes = tmp_path / "shapes"
    (shapes / "a").mkdir(parents=True)
    (shapes / "a" / "one.svg").write_text(SVG.format('<path d="M0 0 H10 V10 Z"/>'), encoding="utf-8")
    (shapes / "a" / "orphan.svg").write_text(SVG.format('<path d="M0 0 H10 V10 Z"/>'), encoding="utf-8")
    path = tmp_path / "library.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        w = csv.DictWriter(handle, fieldnames=lib.CSV_FIELDS)
        w.writeheader()
        base = dict(name="One", category="a", tags="", source="formula", author="me", license="mine", added="2026-01-01", notes="")
        w.writerow({**base, "id": "one"})
        w.writerow({**base, "id": "one"})                       # twice
        w.writerow({**base, "id": "Bad_Id"})                    # not allowed
        w.writerow({**base, "id": "gone"})                      # no file
        w.writerow({**base, "id": "nolicense", "license": ""})  # no provenance
    _, problems = lib.read_rows(path, shapes)
    text = "\n".join(problems)
    assert "appears twice" in text and "must be lowercase" in text and "no file shapes/a/gone.svg" in text
    assert "'license' is empty" in text and "orphan.svg has no row" in text
