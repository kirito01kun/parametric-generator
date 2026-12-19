import { describe, expect, it } from "vitest";
import {
  clampNumber, clampValues, decimalsOf, defaultValues, fieldsFromSchema, formatNumber, isDefault, isInRange, isVisible,
  labelFor, parseNumber, sameValue, stepFor, type CurveField, type NumberField, type ParamSchema,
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

const curveSchema: ParamSchema = {
  properties: {
    profile: { type: "string", enum: ["bulb", "custom"], default: "bulb", description: "Silhouette" },
    base_radius_mm: { type: "number", default: 35, minimum: 15, maximum: 45, show_when: { profile: ["bulb"] } },
    profile_points: {
      type: "array",
      widget: "profile_curve",
      scale_key: "height_mm",
      show_when: { profile: ["custom"] },
      minItems: 4,
      maxItems: 8,
      default: [[0, 35], [0.5, 40], [0.75, 30], [1, 22]],
      description: "Profile curve",
      items: { prefixItems: [{ type: "number", minimum: 0, maximum: 1 }, { type: "number", minimum: 10, maximum: 45 }] },
    },
  },
};
const curveFields = fieldsFromSchema(curveSchema);
const curve = curveFields.find((f) => f.key === "profile_points") as CurveField;

describe("the profile curve field", () => {
  it("is read from the schema", () => {
    expect(curve.kind).toBe("curve");
    expect(curve.def).toEqual([[0, 35], [0.5, 40], [0.75, 30], [1, 22]]);
    expect([curve.minPoints, curve.maxPoints, curve.rMin, curve.rMax]).toEqual([4, 8, 10, 45]);
    expect(curve.scaleKey).toBe("height_mm");
  });

  it("falls back to unsupported when the schema is incomplete", () => {
    const broken = fieldsFromSchema({ properties: { p: { type: "array", widget: "profile_curve", default: [[0, 1]] } } });
    expect(broken[0].kind).toBe("unsupported");
  });

  it("has the default points as its default value", () => {
    expect(defaultValues(curveFields).profile_points).toEqual(curve.def);
    expect(isDefault(curveFields, defaultValues(curveFields))).toBe(true);
  });

  it("is not at its default once a point moved (compared by content)", () => {
    const values = { ...defaultValues(curveFields), profile_points: [[0, 35], [0.5, 41], [0.75, 30], [1, 22]] };
    expect(isDefault(curveFields, values)).toBe(false);
    expect(sameValue([[0, 1]], [[0, 1]])).toBe(true);
    expect(sameValue([[0, 1]], [[0, 2]])).toBe(false);
  });

  it("is pulled inside a lower radius limit", () => {
    const lower = fieldsFromSchema({
      properties: { profile_points: { ...curveSchema.properties!.profile_points, items: { prefixItems: [{ type: "number", minimum: 0, maximum: 1 }, { type: "number", minimum: 10, maximum: 38 }] } } },
    });
    const clamped = clampValues(lower, { profile_points: [[0, 35], [0.5, 40], [1, 22]] });
    expect(clamped.profile_points).toEqual([[0, 35], [0.5, 38], [1, 22]]);
  });
});

describe("show_when", () => {
  const visible = (key: string, profile: string) =>
    isVisible(curveFields.find((f) => f.key === key)!, { profile });

  it("hides a field while the controlling value is not in its list", () => {
    expect(visible("profile_points", "bulb")).toBe(false);
    expect(visible("profile_points", "custom")).toBe(true);
    expect(visible("base_radius_mm", "bulb")).toBe(true);
    expect(visible("base_radius_mm", "custom")).toBe(false);
  });

  it("shows fields that have no rule, and everything before the values are loaded", () => {
    expect(isVisible(curveFields[0], { profile: "custom" })).toBe(true);
    expect(isVisible(curve, {})).toBe(true);
  });

  it("ignores a rule it cannot read", () => {
    const f = fieldsFromSchema({ properties: { x: { type: "number", default: 1, show_when: { a: "b" } } } })[0];
    expect(f.showWhen).toBeNull();
  });
});
