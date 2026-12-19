import { describe, expect, it } from "vitest";
import {
  clampNumber, clampValues, decimalsOf, defaultValues, fieldsFromSchema, formatNumber, isDefault, isInRange,
  labelFor, parseNumber, stepFor, type NumberField, type ParamSchema,
} from "./schema";

const schema: ParamSchema = {
  properties: {
    profile: { type: "string", enum: ["bulb", "cylinder"], default: "bulb", description: "Overall silhouette" },
    height_mm: { type: "number", default: 80, minimum: 40, maximum: 90, description: "Overall height" },
    ribs: { type: "integer", default: 0, minimum: 0, maximum: 24 },
    twist_deg: { type: "number", default: 0, minimum: -360, maximum: 360 },
    smooth: { type: "boolean", default: true },
    weird: { type: "array" },
  },
};

const fields = fieldsFromSchema(schema);
const field = (key: string) => fields.find((f) => f.key === key)!;

describe("labelFor", () => {
  it("splits the unit from the name", () => {
    expect(labelFor("base_radius_mm")).toEqual({ label: "Base radius", unit: "mm" });
    expect(labelFor("twist_deg")).toEqual({ label: "Twist", unit: "°" });
    expect(labelFor("ribs")).toEqual({ label: "Ribs", unit: "" });
    expect(labelFor("mm")).toEqual({ label: "Mm", unit: "" });
  });
});

describe("fieldsFromSchema", () => {
  it("keeps the schema order and builds the right kinds", () => {
    expect(fields.map((f) => f.kind)).toEqual(["choice", "number", "number", "number", "toggle", "unsupported"]);
    expect(fields.map((f) => f.key)).toEqual(["profile", "height_mm", "ribs", "twist_deg", "smooth", "weird"]);
  });

  it("reads limits, defaults and hints", () => {
    const h = field("height_mm") as NumberField;
    expect([h.min, h.max, h.def, h.unit, h.hint]).toEqual([40, 90, 80, "mm", "Overall height"]);
    expect((field("ribs") as NumberField).integer).toBe(true);
  });

  it("falls back safely when a default is missing or wrong", () => {
    const [a, b] = fieldsFromSchema({
      properties: { a: { type: "string", enum: ["x", "y"], default: "z" }, b: { type: "number", minimum: 5 } },
    });
    expect(a).toMatchObject({ kind: "choice", def: "x" });
    expect(b).toMatchObject({ kind: "number", def: 5, max: null });
  });

  it("handles an empty schema", () => {
    expect(fieldsFromSchema({})).toEqual([]);
  });
});

describe("values", () => {
  it("defaults skip unsupported fields", () => {
    expect(defaultValues(fields)).toEqual({ profile: "bulb", height_mm: 80, ribs: 0, twist_deg: 0, smooth: true });
  });

  it("detects when values differ from the defaults", () => {
    const values = defaultValues(fields);
    expect(isDefault(fields, values)).toBe(true);
    expect(isDefault(fields, { ...values, ribs: 3 })).toBe(false);
  });
});

describe("numbers", () => {
  const h = field("height_mm") as NumberField;
  const ribs = field("ribs") as NumberField;

  it("chooses sensible steps", () => {
    expect(stepFor(0.8, 6, false)).toBe(0.1);
    expect(stepFor(40, 90, false)).toBe(0.5);
    expect(stepFor(-360, 360, false)).toBe(1);
    expect(stepFor(0, 24, true)).toBe(1);
    expect(stepFor(null, null, false)).toBe(0.1);
  });

  it("formats to the step's precision", () => {
    expect(decimalsOf(0.5)).toBe(1);
    expect(decimalsOf(1)).toBe(0);
    expect(formatNumber(80, 0.5)).toBe("80.0");
    expect(formatNumber(24, 1)).toBe("24");
  });

  it("parses typed text", () => {
    expect(parseNumber("12.5")).toBe(12.5);
    expect(parseNumber(" 12,5 ")).toBe(12.5);
    expect(parseNumber("")).toBeNull();
    expect(parseNumber("abc")).toBeNull();
    expect(parseNumber("1e999")).toBeNull();
  });

  it("clamps into range and rounds integers", () => {
    expect(clampNumber(500, h)).toBe(90);
    expect(clampNumber(-5, h)).toBe(40);
    expect(clampNumber(7.6, ribs)).toBe(8);
    expect(clampNumber(99, ribs)).toBe(24);
    expect(clampNumber(5, { min: null, max: null, integer: false })).toBe(5);
  });

  it("checks the range", () => {
    expect(isInRange(40, h)).toBe(true);
    expect(isInRange(90.1, h)).toBe(false);
    expect(isInRange(1e9, { min: null, max: null })).toBe(true);
  });
});

describe("clampValues", () => {
  it("pulls numbers inside the new range and leaves everything else alone", () => {
    const narrower = fieldsFromSchema({
      properties: {
        ...schema.properties,
        height_mm: { type: "number", default: 80, minimum: 40, maximum: 60 },
      },
    });
    const clamped = clampValues(narrower, { profile: "bulb", height_mm: 150, ribs: 5, smooth: false });
    expect(clamped).toEqual({ profile: "bulb", height_mm: 60, ribs: 5, smooth: false });
  });

  it("does not change the values it was given", () => {
    const values = { height_mm: 150 };
    clampValues(fields, values);
    expect(values.height_mm).toBe(150);
  });
});
