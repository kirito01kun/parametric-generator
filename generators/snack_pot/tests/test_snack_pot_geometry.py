import itertools
import json
import math
from pathlib import Path

import numpy as np
import pytest
import trimesh
from pydantic import ValidationError

from generators.snack_pot import geometry as geo
from generators.snack_pot.generator import GENERATOR, SnackPotParams, _sizes
from parametric_generator.build_volume import BUILD_VOLUMES_MM, safe_size
from parametric_generator.validate import has_errors, validate

PRESETS = json.loads((Path(__file__).parents[1] / "presets.json").read_text())


def build(**kw):
    p = SnackPotParams(**kw)
    return p, GENERATOR.build(p)


def shells(mesh):
    """The two shells, the pot (taller) first."""
    parts = sorted(mesh.split(only_watertight=False), key=lambda m: -m.bounds[1][2])
    return parts


def radii_at(mesh, z):
    """Distances from the shell's own axis of every point where the plane z cuts it (a round shell: its inside and outside wall)."""
    cx, cy = (mesh.bounds[0][:2] + mesh.bounds[1][:2]) / 2
    seg = trimesh.intersections.mesh_plane(mesh, [0, 0, 1], [0, 0, z]).reshape(-1, 3)
    return np.hypot(seg[:, 0] - cx, seg[:, 1] - cy)


# --- the shapes -----------------------------------------------------------------------------------------------------------------------

def test_shape_factor_of_a_circle_is_one():
    assert np.allclose(geo.shape_factor(0, 0.3, np.linspace(0, 6, 50)), 1.0)


def test_a_sharp_polygon_has_corners_at_1_and_flats_at_cos_pi_over_n():
    for sides in (4, 6, 8):
        corner = np.pi / sides  # flats are centred on +X, so the first corner is half a sector away
        assert geo.shape_factor(sides, 0.0, np.array([corner]))[0] == pytest.approx(1.0)
        assert geo.shape_factor(sides, 0.0, np.array([0.0]))[0] == pytest.approx(math.cos(np.pi / sides))
        assert geo.flat_factor(sides, 0.0) == pytest.approx(math.cos(np.pi / sides))


def test_softness_one_is_a_circle_and_the_corners_never_move():
    theta = np.linspace(0, 2 * np.pi, 200)
    assert np.allclose(geo.shape_factor(6, 1.0, theta), 1.0)
    assert geo.shape_factor(6, 0.5, np.array([np.pi / 6]))[0] == pytest.approx(1.0)


def test_extent_of_a_square_is_its_width_both_ways():
    ex, ey = geo.outline_extent(4, 0.0)
    assert ex == pytest.approx(2 * math.cos(math.pi / 4)) and ey == pytest.approx(ex)  # a square of side sqrt(2)


def test_points_around_make_every_corner_a_point():
    for sides in (0, 4, 6, 8):
        for requested in (48, 96, 100, 101, 240):
            n = geo.points_around(requested, sides)
            assert n >= requested and n % (2 * sides if sides else 2) == 0


def test_revolving_a_rectangle_gives_a_closed_cylinder_of_the_right_volume():
    profile = [(0.0, 0.0), (10.0, 0.0), (10.0, 5.0), (0.0, 5.0)]
    m = geo.revolve(profile, 360)
    assert m.is_watertight and m.is_winding_consistent and m.volume > 0
    assert m.volume == pytest.approx(0.5 * 360 * 100 * math.sin(2 * math.pi / 360) * 5, rel=1e-9)  # the 360-gon prism


def test_a_profile_listed_the_wrong_way_round_still_gives_outward_normals():
    profile = [(0.0, 0.0), (0.0, 5.0), (10.0, 5.0), (10.0, 0.0)]
    m = geo.revolve(profile, 64)
    assert m.is_watertight and m.volume > 0


# --- the pot and the lid -------------------------------------------------------------------------------------------------------------------

def test_default_is_a_pot_and_a_lid_two_closed_solids_on_the_bed_and_deterministic():
    p, m = build()
    assert m.is_watertight and m.is_winding_consistent and m.body_count == 2
    assert abs(m.bounds[0][2]) < 1e-9
    assert all(part.is_watertight and part.volume > 0 for part in shells(m))
    assert np.array_equal(m.vertices, GENERATOR.build(p).vertices)
    assert not has_errors(validate(m, build_volume=safe_size(p.build_volume)))


def test_pot_volume_matches_the_hand_calculation():
    """A straight round pot: floor disc + ring wall, as 192-gons (the mesh is a polygon, not a circle)."""
    p, m = build(taper_mm=0, width_mm=60, height_mm=50, wall_mm=2, floor_mm=3, segments=192, print_part="pot")
    n, area = 192, lambda r: 0.5 * 192 * r * r * math.sin(2 * math.pi / 192)
    expected = area(30) * 3 + (area(30) - area(28)) * (50 - 3)
    assert m.volume == pytest.approx(expected, rel=1e-6)


def test_lid_volume_matches_the_hand_calculation():
    """Disc + the plug ring, for a straight pot, ignoring the tip's chamfer (added back below)."""
    p, m = build(taper_mm=0, width_mm=60, height_mm=50, wall_mm=2, lid_thickness_mm=3, lid_overhang_mm=2,
                 plug_height_mm=6, plug_wall_mm=1.6, clearance_mm=0.4, segments=192, print_part="lid")
    area = lambda r: 0.5 * 192 * r * r * math.sin(2 * math.pi / 192)  # noqa: E731
    plug_out, plug_in = 30 - 2 - 0.4, 30 - 2 - 0.4 - 1.6
    chamfer = 0.8  # the outer top edge: a triangle of 0.8 x 0.8 turned around the ring, centroid 0.8/3 inside the outer radius
    chamfer_removed = 0.5 * 0.8 * 0.8 * 2 * math.pi * (plug_out - 0.8 / 3)
    expected = area(32) * 3 + (area(plug_out) - area(plug_in)) * 6 - chamfer_removed
    assert m.volume == pytest.approx(expected, rel=0.01)


def test_the_lid_plug_fits_the_pot_with_the_clearance():
    """At the rim, the inside of the pot minus the plug is the clearance; the plug is as deep as asked."""
    p, m = build(taper_mm=0, wall_mm=1.6, clearance_mm=0.3, plug_height_mm=5, lid_thickness_mm=2.4, segments=192)
    pot, lid = shells(m)
    inside_at_rim = radii_at(pot, p.height_mm - 0.01).min()
    plug_outer = radii_at(lid, p.lid_thickness_mm + 1.0).max()
    assert inside_at_rim - plug_outer == pytest.approx(0.3, abs=0.02)
    assert lid.bounds[1][2] == pytest.approx(p.lid_thickness_mm + p.plug_height_mm)


def test_the_plug_follows_a_flared_wall_so_it_never_touches_it():
    """Seated at depth d below the rim the pot's inside is smaller than at the rim; the plug must be too."""
    p, m = build(taper_mm=12, height_mm=60, width_mm=80, plug_height_mm=8, clearance_mm=0.25, segments=192)
    pot, lid = shells(m)
    for depth in (0.5, 2, 4, 6, 7.9):
        inside = radii_at(pot, p.height_mm - depth).min()
        plug = radii_at(lid, p.lid_thickness_mm + depth).max()  # printed upside down: a point `depth` into the pot is `depth` above the disc
        assert inside - plug >= 0.25 - 0.02, (depth, inside, plug)


def test_wall_of_a_flared_pot_is_square_to_the_wall():
    p, m = build(taper_mm=15, height_mm=60, width_mm=80, wall_mm=1.6, segments=192, print_part="pot")
    lean = math.atan2(15, 60)
    z = 30.0
    r = radii_at(m, z)
    outer, inner = r.max(), r[r < r.max() - 0.5].max()  # the outside wall and the inside wall
    assert (outer - inner) * math.cos(lean) == pytest.approx(1.6, abs=0.03)


@pytest.mark.parametrize("shape,sides", [("square", 4), ("hexagon", 6), ("octagon", 8)])
def test_a_polygon_pot_is_as_wide_as_asked_across_the_flats(shape, sides):
    p, m = build(shape=shape, corner_softness=0.0, width_mm=64, print_part="pot", taper_mm=0, height_mm=40)
    width_x = m.bounds[1][0] - m.bounds[0][0]
    assert width_x == pytest.approx(64, abs=0.01)  # a flat face is centred on +X
    ey = m.bounds[1][1] - m.bounds[0][1]
    assert ey >= 64 - 0.01


def test_a_round_pot_is_as_wide_as_asked():
    p, m = build(width_mm=70, print_part="pot", segments=192)
    assert m.bounds[1][0] - m.bounds[0][0] == pytest.approx(70, abs=0.01)


def test_only_one_part_when_asked():
    _, pot = build(print_part="pot")
    _, lid = build(print_part="lid")
    _, both = build()
    assert pot.body_count == lid.body_count == 1 and both.body_count == 2
    assert pot.volume + lid.volume == pytest.approx(both.volume, rel=1e-9)
    assert lid.bounds[1][2] < pot.bounds[1][2]


# --- the layout ----------------------------------------------------------------------------------------------------------------------

def test_the_two_parts_stand_side_by_side_with_the_gap_and_the_pair_is_centred():
    p, m = build(layout_gap_mm=10)
    pot, lid = shells(m)
    assert lid.bounds[0][0] - pot.bounds[1][0] == pytest.approx(10, abs=1e-6)
    assert (m.bounds[0][0] + m.bounds[1][0]) == pytest.approx(0, abs=1e-6)
    assert (pot.bounds[0][1] + pot.bounds[1][1]) == pytest.approx(0, abs=1e-6)
    assert (lid.bounds[0][1] + lid.bounds[1][1]) == pytest.approx(0, abs=1e-6)


def test_in_a_tall_box_the_pair_lies_along_the_longer_side_of_the_bed():
    wide = BUILD_VOLUMES_MM["wide"]
    tall = BUILD_VOLUMES_MM["tall"]
    assert wide[0] > wide[1] and tall[1] > tall[0]  # the premise: tall boxes are longer in Y
    _, m = build(build_volume="tall", width_mm=60, height_mm=80)
    size = m.bounds[1] - m.bounds[0]
    assert size[1] > size[0]


# --- limits --------------------------------------------------------------------------------------------------------------------------

def test_each_part_must_fit_the_box_but_the_pair_may_be_wider():
    box = safe_size("wide")
    p, m = build(width_mm=110, taper_mm=14, height_mm=42)  # two 114 mm parts side by side: 236 mm, over the box
    assert m.bounds[1][0] - m.bounds[0][0] > box[0]
    assert not has_errors(validate(m, build_volume=box))
    with pytest.raises(ValidationError, match="lid would be"):
        SnackPotParams(width_mm=142, taper_mm=0)  # the pot fits (142 < 145) but the lid, 4 mm wider on each side, does not


def test_too_tall_for_the_box_is_refused_in_wide_and_fine_in_tall():
    with pytest.raises(ValidationError, match="pot would be"):
        SnackPotParams(build_volume="wide", height_mm=120)
    build(build_volume="tall", height_mm=120, width_mm=60)


def test_a_wall_that_flares_too_much_is_refused():
    with pytest.raises(ValidationError, match="Too flared"):
        SnackPotParams(height_mm=25, taper_mm=30, width_mm=100)


def test_a_base_that_is_too_narrow_is_refused():
    with pytest.raises(ValidationError, match="base would be only"):
        SnackPotParams(width_mm=40, taper_mm=14)


def test_a_pot_too_low_for_its_plug_is_refused():
    with pytest.raises(ValidationError, match="too low for its lid"):
        SnackPotParams(height_mm=25, floor_mm=6, plug_height_mm=15)


def test_a_plug_that_would_close_the_opening_is_refused():
    with pytest.raises(ValidationError, match="too narrow"):
        SnackPotParams(width_mm=30, wall_mm=4, plug_wall_mm=4, taper_mm=0, clearance_mm=0.8)


@pytest.mark.parametrize("shape", ["round", "square", "hexagon", "octagon"])
def test_every_shape_at_its_smallest_and_largest_builds_or_is_refused_clearly(shape):
    ranges = {"width_mm": (30, 140), "height_mm": (25, 95), "taper_mm": (0, 30), "wall_mm": (0.8, 4.0),
              "floor_mm": (1.0, 6.0), "lid_thickness_mm": (1.2, 6.0), "plug_height_mm": (2.0, 15.0), "plug_wall_mm": (1.0, 4.0),
              "clearance_mm": (0.05, 0.8), "lid_overhang_mm": (0, 6.0), "segments": (48, 240), "corner_softness": (0.0, 1.0)}
    rng = np.random.default_rng(5)
    keys = list(ranges)
    corners = [dict(zip(keys, c)) for c in itertools.product(*[(ranges[k][0], ranges[k][1]) for k in ("width_mm", "height_mm", "taper_mm", "wall_mm")])]
    for _ in range(12):
        corners.append({k: float(rng.uniform(*ranges[k])) for k in keys})
    built = 0
    for values in corners:
        values["segments"] = int(values.get("segments", 96))
        try:
            p = SnackPotParams(shape=shape, **values)
        except ValidationError as err:
            assert any(word in str(err) for word in ("too", "Too", "would be", "base")), err  # refused with a message, never a bad mesh
            continue
        m = GENERATOR.build(p)
        built += 1
        assert m.is_watertight and m.is_winding_consistent and m.body_count == 2 and m.volume > 0, values
        assert not has_errors(validate(m, build_volume=safe_size(p.build_volume))), values
    assert built > 3


# --- presets -------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", sorted(PRESETS))
def test_every_preset_is_a_clean_pair_without_warnings(name):
    p, m = build(**PRESETS[name])
    assert m.body_count == 2 and m.is_watertight
    assert validate(m, build_volume=safe_size(p.build_volume)) == []


def test_the_clearance_is_the_only_thing_that_changes_the_fit():
    """A tighter clearance moves only the plug: the pot is the same mesh."""
    _, a = build(clearance_mm=0.2, print_part="pot")
    _, b = build(clearance_mm=0.4, print_part="pot")
    assert np.allclose(a.vertices, b.vertices)
    _, la = build(clearance_mm=0.2, print_part="lid")
    _, lb = build(clearance_mm=0.4, print_part="lid")
    assert la.volume > lb.volume  # a wider gap: a smaller plug
