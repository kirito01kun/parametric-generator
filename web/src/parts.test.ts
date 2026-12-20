import { describe, expect, it } from "vitest";
import { defaultPart, normalizeLinkedParts, normalizeParts, syncParts, valuesAfterChange } from "./parts";
import { fieldsFromSchema, type ParamSchema, type PartList, type PartsField } from "./schema";

const POINTS = [[0, 30], [0.25, 36], [0.6, 32], [1, 24]];
const A = { ribs: 0 }, B = { ribs: 8 }, C = { ribs: 12 };
const PARTS: PartList = [A, B, C];

describe("syncParts", () => {
  it("leaves the parts alone while a point is dragged", () => {
    expect(syncParts(POINTS, [[0, 30], [0.3, 38], [0.6, 32], [1, 24]], PARTS)).toBe(PARTS);
  });

  it("splits a part in two when a point is added inside it; both halves keep its settings", () => {
    const added = [[0, 30], [0.25, 36], [0.45, 34], [0.6, 32], [1, 24]]; // inside part 2 (0.25..0.6)
    expect(syncParts(POINTS, added, PARTS)).toEqual([A, B, B, C]);
    const first = [[0, 30], [0.1, 33], [0.25, 36], [0.6, 32], [1, 24]]; // inside part 1
    expect(syncParts(POINTS, first, PARTS)).toEqual([A, A, B, C]);
    const last = [[0, 30], [0.25, 36], [0.6, 32], [0.8, 28], [1, 24]]; // inside part 3
    expect(syncParts(POINTS, last, PARTS)).toEqual([A, B, C, C]);
  });

  it("merges two parts when a point is removed; the lower one's settings stay", () => {
    expect(syncParts(POINTS, [[0, 30], [0.6, 32], [1, 24]], PARTS)).toEqual([A, C]); // point 2 gone: parts 1 and 2 merge
    expect(syncParts(POINTS, [[0, 30], [0.25, 36], [1, 24]], PARTS)).toEqual([A, B]); // point 3 gone: parts 2 and 3 merge
  });

  it("does not change the list it was given", () => {
    const copy = JSON.stringify(PARTS);
    syncParts(POINTS, [[0, 30], [0.6, 32], [1, 24]], PARTS);
    expect(JSON.stringify(PARTS)).toBe(copy);
  });
});

describe("normalizeParts", () => {
  it("cuts extra parts and fills missing ones", () => {
    expect(normalizeParts(PARTS, 2, A)).toEqual([A, B]);
    expect(normalizeParts(PARTS, 5, A)).toEqual([A, B, C, A, A]);
    expect(normalizeParts(PARTS, 3, A)).toBe(PARTS);
  });
});

const schema: ParamSchema = {
  properties: {
    profile_points: {
      type: "array", widget: "profile_curve", minItems: 4, maxItems: 8, default: POINTS,
      items: { prefixItems: [{ type: "number", minimum: 0, maximum: 1 }, { type: "number", minimum: 10, maximum: 45 }] },
    },
    parts: {
      type: "array", widget: "part_styles", curve_key: "profile_points", minItems: 3, maxItems: 7,
      default: PARTS, items: { $ref: "#/$defs/PartStyle" },
    },
  },
  $defs: { PartStyle: { properties: { ribs: { type: "integer", default: 0, minimum: 0, maximum: 24 } } } },
};
const fields = fieldsFromSchema(schema);
const partsField = fields.find((f) => f.key === "parts") as PartsField;

describe("valuesAfterChange", () => {
  const values = { profile_points: POINTS, parts: PARTS };

  it("keeps the parts in step with the points", () => {
    const next = valuesAfterChange(fields, values, "profile_points", [[0, 30], [0.6, 32], [1, 24]]);
    expect(next.parts).toEqual([A, C]);
    expect(next.profile_points).toEqual([[0, 30], [0.6, 32], [1, 24]]);
  });

  it("sets any other setting without touching the parts", () => {
    const next = valuesAfterChange(fields, { ...values, height_mm: 80 }, "height_mm", 90);
    expect(next.height_mm).toBe(90);
    expect(next.parts).toBe(PARTS);
  });

  it("does nothing special when the form has no parts for the curve", () => {
    const curveOnly = fields.filter((f) => f.key !== "parts");
    expect(valuesAfterChange(curveOnly, { profile_points: POINTS }, "profile_points", [[0, 30], [1, 24]])).toEqual({
      profile_points: [[0, 30], [1, 24]],
    });
  });
});

describe("normalizeLinkedParts", () => {
  it("makes the parts as many as the curve has stretches", () => {
    const five = [[0, 30], [0.2, 33], [0.4, 36], [0.7, 32], [1, 24]];
    expect(normalizeLinkedParts(fields, { profile_points: five, parts: PARTS }).parts).toEqual([A, B, C, C]);
    const four = POINTS;
    expect(normalizeLinkedParts(fields, { profile_points: four, parts: [A, B, C, C] }).parts).toEqual([A, B, C]);
  });
});

describe("defaultPart", () => {
  it("has every setting at its default", () => {
    expect(defaultPart(partsField)).toEqual({ ribs: 0 });
  });
});
