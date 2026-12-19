import numpy as np
import pytest

from parametric_generator.curves import pchip

# The same values are checked in web/src/curve.test.ts: the editor must draw what the generator builds.
POINTS_A = [(0, 35), (0.25, 41.5), (0.5, 40.5), (0.75, 32.5), (1, 22)]
GOLDEN_A = {0: 35.0, 0.1: 38.763999999999996, 0.25: 41.5, 0.4: 41.108000000000004, 0.5: 40.5,
            0.6: 38.29978378378379, 0.9: 26.516216216216215, 1: 22.0}
POINTS_B = [(0, 20), (0.1, 20), (0.4, 45), (0.8, 12), (1, 30)]
GOLDEN_B = {0.05: 20.0, 0.3: 38.51851851851852, 0.7: 17.156250000000004, 0.95: 23.039062499999993}


def _eval(points, x):
    xs, ys = zip(*points)
    return float(pchip(xs, ys, x))


@pytest.mark.parametrize("points,golden", [(POINTS_A, GOLDEN_A), (POINTS_B, GOLDEN_B)])
def test_matches_the_golden_values(points, golden):
    for x, expected in golden.items():
        assert _eval(points, x) == pytest.approx(expected, abs=1e-9)


def test_goes_through_every_point():
    for x, y in POINTS_B:
        assert _eval(POINTS_B, x) == pytest.approx(y)


def test_never_overshoots_between_points():
    rng = np.random.default_rng(7)
    for _ in range(50):
        xs = np.sort(rng.uniform(0, 1, 6))
        xs = xs + np.arange(6) * 0.01  # strictly increasing
        ys = rng.uniform(10, 60, 6)
        dense = np.linspace(xs[0], xs[-1], 400)
        values = pchip(xs, ys, dense)
        for a in range(5):
            inside = values[(dense >= xs[a]) & (dense <= xs[a + 1])]
            assert inside.min() >= min(ys[a], ys[a + 1]) - 1e-9
            assert inside.max() <= max(ys[a], ys[a + 1]) + 1e-9


def test_two_points_are_a_straight_line():
    assert _eval([(0, 10), (1, 30)], 0.25) == pytest.approx(15)


def test_holds_the_end_values_outside_the_range():
    assert _eval(POINTS_A, -1) == 35 and _eval(POINTS_A, 2) == 22


def test_array_in_array_out():
    xs, ys = zip(*POINTS_A)
    t = np.linspace(0, 1, 12)[:, None]
    assert pchip(xs, ys, t).shape == (12, 1)


def test_needs_increasing_x():
    with pytest.raises(ValueError, match="increasing"):
        pchip([0, 0.5, 0.5, 1], [1, 2, 3, 4], 0.3)
    with pytest.raises(ValueError, match="increasing"):
        pchip([0], [1], 0.3)
