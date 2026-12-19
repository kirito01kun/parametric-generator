"""Smooth curves through control points, shared by generators and (ported line for line) by the web curve editor.

`pchip` is monotone piecewise cubic Hermite interpolation (Fritsch-Carlson): the curve goes through every
point, is smooth, and never overshoots between two points. A control point can therefore not push the
curve past the limits the points themselves respect, so a size limit on the points is a limit on the curve.

The same algorithm is in `web/src/curve.ts`; `core/tests/test_curves.py` and `web/src/curve.test.ts`
share golden values so the editor draws exactly what the generator builds.
"""
from __future__ import annotations

import numpy as np


def _end_slope(h0: float, h1: float, d0: float, d1: float) -> float:
    """Three-point end slope, kept monotone (shape-preserving)."""
    slope = ((2 * h0 + h1) * d0 - h0 * d1) / (h0 + h1)
    if np.sign(slope) != np.sign(d0):
        return 0.0
    if np.sign(d0) != np.sign(d1) and abs(slope) > 3 * abs(d0):
        return 3 * d0
    return float(slope)


def pchip(xs, ys, x):
    """Value at `x` (scalar or array) of the monotone cubic through the points (xs[i], ys[i]).

    `xs` must be strictly increasing and have at least two points. Outside [xs[0], xs[-1]] the curve
    is held at the end values.
    """
    xs = np.asarray(xs, dtype=float)
    ys = np.asarray(ys, dtype=float)
    n = len(xs)
    if n < 2 or np.any(np.diff(xs) <= 0):
        raise ValueError("pchip needs at least two points with increasing x")
    h = np.diff(xs)
    delta = np.diff(ys) / h
    slope = np.zeros(n)
    if n == 2:
        slope[:] = delta[0]
    else:
        for k in range(1, n - 1):
            if delta[k - 1] * delta[k] > 0:
                w1, w2 = 2 * h[k] + h[k - 1], h[k] + 2 * h[k - 1]
                slope[k] = (w1 + w2) / (w1 / delta[k - 1] + w2 / delta[k])
        slope[0] = _end_slope(h[0], h[1], delta[0], delta[1])
        slope[-1] = _end_slope(h[-1], h[-2], delta[-1], delta[-2])

    x = np.clip(np.asarray(x, dtype=float), xs[0], xs[-1])
    i = np.clip(np.searchsorted(xs, x, side="right") - 1, 0, n - 2)
    s = (x - xs[i]) / h[i]
    s2, s3 = s * s, s * s * s
    return (
        (2 * s3 - 3 * s2 + 1) * ys[i]
        + (s3 - 2 * s2 + s) * h[i] * slope[i]
        + (-2 * s3 + 3 * s2) * ys[i + 1]
        + (s3 - s2) * h[i] * slope[i + 1]
    )
