// The profile curve: a smooth line through control points, and the edits the curve editor makes.
// Pure functions, no React. `makeCurve` is the same algorithm as core/parametric_generator/curves.py
// (monotone cubic, Fritsch-Carlson); both test suites check the same golden values, so the editor draws
// exactly what the generator builds.
import type { Points } from "./schema";

/** Smallest height difference between neighbouring points (fraction of the height); the API refuses less. */
export const MIN_GAP = 0.03;

export type Limits = { rMin: number; rMax: number; minPoints: number; maxPoints: number };

function endSlope(h0: number, h1: number, d0: number, d1: number): number {
  const slope = ((2 * h0 + h1) * d0 - h0 * d1) / (h0 + h1);
  if (Math.sign(slope) !== Math.sign(d0)) return 0;
  if (Math.sign(d0) !== Math.sign(d1) && Math.abs(slope) > 3 * Math.abs(d0)) return 3 * d0;
  return slope;
}

/** Returns r(t) for the points (heights strictly increasing). Held at the end values outside 0..1. */
export function makeCurve(points: Points): (t: number) => number {
  const n = points.length;
  const xs = points.map((p) => p[0]);
  const ys = points.map((p) => p[1]);
  const h = xs.slice(1).map((x, i) => x - xs[i]);
  const delta = h.map((hi, i) => (ys[i + 1] - ys[i]) / hi);
  const slope = new Array<number>(n).fill(0);
  if (n === 2) {
    slope[0] = slope[1] = delta[0];
  } else {
    for (let k = 1; k < n - 1; k++) {
      if (delta[k - 1] * delta[k] > 0) {
        const w1 = 2 * h[k] + h[k - 1];
        const w2 = h[k] + 2 * h[k - 1];
        slope[k] = (w1 + w2) / (w1 / delta[k - 1] + w2 / delta[k]);
      }
    }
    slope[0] = endSlope(h[0], h[1], delta[0], delta[1]);
    slope[n - 1] = endSlope(h[n - 2], h[n - 3], delta[n - 2], delta[n - 3]);
  }

  return (t: number) => {
    const x = Math.min(xs[n - 1], Math.max(xs[0], t));
    let i = 0;
    while (i < n - 2 && xs[i + 1] <= x) i++; // the segment that holds x (like searchsorted, side "right")
    const s = (x - xs[i]) / h[i];
    const s2 = s * s;
    const s3 = s2 * s;
    return (
      (2 * s3 - 3 * s2 + 1) * ys[i] +
      (s3 - 2 * s2 + s) * h[i] * slope[i] +
      (-2 * s3 + 3 * s2) * ys[i + 1] +
      (s3 - s2) * h[i] * slope[i + 1]
    );
  };
}

/** `count + 1` points [t, r] along the curve, for drawing. */
export function sampleCurve(points: Points, count = 80): Points {
  const curve = makeCurve(points);
  return Array.from({ length: count + 1 }, (_, i) => [i / count, curve(i / count)]);
}

const round = (n: number, places: number) => Math.round(n * 10 ** places) / 10 ** places;

/**
 * Move point `i`. The first and last point keep their height (base and top); the others stay between
 * their neighbours. Heights are rounded to 0.001 and radii to 0.1 mm.
 */
export function movePoint(points: Points, i: number, t: number, r: number, lim: Limits): Points {
  const radius = round(Math.min(lim.rMax, Math.max(lim.rMin, r)), 1);
  const last = points.length - 1;
  let height = points[i][0];
  if (i > 0 && i < last) {
    // round the bounds inwards so the gap is still big enough after the height is rounded to 0.001
    const low = Math.ceil((points[i - 1][0] + MIN_GAP) * 1000 - 1e-9) / 1000;
    const high = Math.floor((points[i + 1][0] - MIN_GAP) * 1000 + 1e-9) / 1000;
    if (low <= high) height = round(Math.min(high, Math.max(low, t)), 3);
  }
  return points.map((p, k) => (k === i ? [height, radius] : p));
}

/** Insert a point in the widest gap, on the curve so the shape does not change. Null when there is no room. */
export function addPoint(points: Points, lim: Limits): Points | null {
  if (points.length >= lim.maxPoints) return null;
  let at = 0;
  for (let i = 1; i < points.length - 1; i++) {
    if (points[i + 1][0] - points[i][0] > points[at + 1][0] - points[at][0]) at = i;
  }
  if (points[at + 1][0] - points[at][0] < 2 * MIN_GAP) return null;
  const t = round((points[at][0] + points[at + 1][0]) / 2, 3);
  const r = round(Math.min(lim.rMax, Math.max(lim.rMin, makeCurve(points)(t))), 1);
  return [...points.slice(0, at + 1), [t, r], ...points.slice(at + 1)];
}

/** Remove an inner point. The first, the last and anything below the minimum count stay. */
export function removePoint(points: Points, i: number, lim: Limits): Points {
  if (i <= 0 || i >= points.length - 1 || points.length <= lim.minPoints) return points;
  return points.filter((_, k) => k !== i);
}
