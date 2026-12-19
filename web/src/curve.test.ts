import { describe, expect, it } from "vitest";
import { addPoint, makeCurve, MIN_GAP, movePoint, removePoint, sampleCurve, type Limits } from "./curve";

// Same values as core/tests/test_curves.py
const A = [[0, 35], [0.25, 41.5], [0.5, 40.5], [0.75, 32.5], [1, 22]];
const GOLDEN_A: [number, number][] = [[0, 35], [0.1, 38.764], [0.25, 41.5], [0.4, 41.108], [0.5, 40.5], [0.6, 38.29978378378379], [0.9, 26.516216216216215], [1, 22]];
const B = [[0, 20], [0.1, 20], [0.4, 45], [0.8, 12], [1, 30]];
const GOLDEN_B: [number, number][] = [[0.05, 20], [0.3, 38.51851851851852], [0.7, 17.15625], [0.95, 23.03906249999999]];

const LIM: Limits = { rMin: 10, rMax: 45, minPoints: 4, maxPoints: 8 };

describe("makeCurve", () => {
  it("matches the generator's golden values", () => {
    for (const [points, golden] of [[A, GOLDEN_A], [B, GOLDEN_B]] as const) {
      const curve = makeCurve(points as number[][]);
      for (const [t, r] of golden) expect(curve(t)).toBeCloseTo(r, 9);
    }
  });

  it("goes through every point and holds the ends outside 0..1", () => {
    const curve = makeCurve(B);
    for (const [t, r] of B) expect(curve(t)).toBeCloseTo(r, 9);
    expect(curve(-1)).toBe(20);
    expect(curve(2)).toBe(30);
  });

  it("is a straight line through two points", () => {
    expect(makeCurve([[0, 10], [1, 30]])(0.25)).toBeCloseTo(15, 9);
  });

  it("never overshoots between two points", () => {
    const curve = makeCurve(B);
    for (let t = 0; t <= 0.4; t += 0.01) expect(curve(t)).toBeLessThanOrEqual(45 + 1e-9);
    for (let t = 0.4; t <= 0.8; t += 0.01) expect(curve(t)).toBeGreaterThanOrEqual(12 - 1e-9);
  });
});

describe("sampleCurve", () => {
  it("gives count + 1 points from the base to the top", () => {
    const s = sampleCurve(A, 10);
    expect(s).toHaveLength(11);
    expect(s[0]).toEqual([0, 35]);
    expect(s[10][0]).toBe(1);
  });
});

describe("movePoint", () => {
  it("moves an inner point in both directions", () => {
    expect(movePoint(A, 2, 0.55, 30, LIM)[2]).toEqual([0.55, 30]);
  });

  it("keeps the first and last point at the base and the top", () => {
    expect(movePoint(A, 0, 0.3, 20, LIM)[0]).toEqual([0, 20]);
    expect(movePoint(A, 4, 0.2, 25, LIM)[4]).toEqual([1, 25]);
  });

  it("keeps an inner point between its neighbours", () => {
    expect(movePoint(A, 2, 0.9, 40, LIM)[2][0]).toBeCloseTo(0.75 - MIN_GAP, 9);
    expect(movePoint(A, 2, 0.0, 40, LIM)[2][0]).toBeCloseTo(0.25 + MIN_GAP, 9);
  });

  it("keeps the radius inside the limits and rounds it", () => {
    expect(movePoint(A, 1, 0.25, 99, LIM)[1][1]).toBe(45);
    expect(movePoint(A, 1, 0.25, 3, LIM)[1][1]).toBe(10);
    expect(movePoint(A, 1, 0.25, 30.04, LIM)[1][1]).toBe(30);
  });

  it("leaves a gap the API accepts after rounding", () => {
    const odd = [[0, 30], [0.1234, 30], [0.5, 30], [0.8, 30], [1, 30]];
    const moved = movePoint(odd, 2, 0.0, 30, LIM);
    expect(moved[2][0] - moved[1][0]).toBeGreaterThanOrEqual(MIN_GAP - 1e-9);
  });

  it("does not change the list it was given", () => {
    const copy = JSON.stringify(A);
    movePoint(A, 2, 0.6, 20, LIM);
    expect(JSON.stringify(A)).toBe(copy);
  });
});

describe("addPoint", () => {
  it("adds a point in the widest gap, on the curve", () => {
    const points = [[0, 30], [0.2, 35], [0.9, 25], [1, 28]];
    const next = addPoint(points, LIM)!;
    expect(next).toHaveLength(5);
    expect(next[2][0]).toBe(0.55);
    expect(next[2][1]).toBeCloseTo(Math.round(makeCurve(points)(0.55) * 10) / 10, 9);
  });

  it("refuses at the maximum or when there is no room", () => {
    const full = Array.from({ length: 8 }, (_, i) => [i / 7, 30]);
    expect(addPoint(full, LIM)).toBeNull();
    expect(addPoint([[0, 30], [0.04, 30], [0.07, 30], [1.0, 30]].slice(0, 3).concat([[0.1, 30]]), { ...LIM, maxPoints: 8 })).toBeNull();
  });
});

describe("removePoint", () => {
  const five = A;
  it("removes an inner point", () => {
    expect(removePoint(five, 2, LIM)).toHaveLength(4);
  });
  it("keeps the ends and the minimum count", () => {
    expect(removePoint(five, 0, LIM)).toBe(five);
    expect(removePoint(five, 4, LIM)).toBe(five);
    const four = removePoint(five, 2, LIM);
    expect(removePoint(four, 1, LIM)).toBe(four);
  });
});
