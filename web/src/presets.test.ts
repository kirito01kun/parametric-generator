import { describe, expect, it } from "vitest";
import { activePreset, parsePresets, presetLabel, presetValues, type Presets } from "./presets";
import { defaultValues, fieldsFromSchema } from "./schema";

const fields = fieldsFromSchema({
  properties: {
    profile: { type: "string", enum: ["bulb", "cylinder", "custom"], default: "bulb" },
    height_mm: { type: "number", default: 80, minimum: 40, maximum: 170 },
    ribs: { type: "integer", default: 0, minimum: 0, maximum: 24 },
    profile_points: {
      type: "array", widget: "profile_curve", minItems: 4, maxItems: 8, default: [[0, 30], [0.4, 35], [0.7, 30], [1, 25]],
      items: { prefixItems: [{ type: "number", minimum: 0, maximum: 1 }, { type: "number", minimum: 10, maximum: 45 }] },
    },
  },
});

const presets: Presets = {
  classic: {},
  ribbed: { profile: "cylinder", height_mm: 85, ribs: 12 },
  curvy: { profile: "custom", profile_points: [[0, 20], [0.3, 30], [0.6, 25], [1, 15]] },
};

describe("presetLabel", () => {
  it("makes a readable name", () => {
    expect(presetLabel("twisted-tulip")).toBe("Twisted tulip");
    expect(presetLabel("hex_tower")).toBe("Hex tower");
    expect(presetLabel("classic")).toBe("Classic");
  });
});

describe("presetValues", () => {
  it("puts the preset's values on top of the defaults", () => {
    expect(presetValues(fields, presets.ribbed)).toEqual({ ...defaultValues(fields), profile: "cylinder", height_mm: 85, ribs: 12 });
  });

  it("is the defaults for an empty preset", () => {
    expect(presetValues(fields, presets.classic)).toEqual(defaultValues(fields));
  });

  it("carries a curve and ignores keys the form does not have", () => {
    const values = presetValues(fields, { ...presets.curvy, not_a_setting: 3 });
    expect(values.profile_points).toEqual([[0, 20], [0.3, 30], [0.6, 25], [1, 15]]);
    expect("not_a_setting" in values).toBe(false);
  });
});

describe("activePreset", () => {
  it("finds the preset the form is showing", () => {
    expect(activePreset(fields, presets, presetValues(fields, presets.ribbed))).toBe("ribbed");
    expect(activePreset(fields, presets, presetValues(fields, presets.curvy))).toBe("curvy");
  });

  it("treats the defaults as the preset with no changes", () => {
    expect(activePreset(fields, presets, defaultValues(fields))).toBe("classic");
  });

  it("is null once anything differs", () => {
    expect(activePreset(fields, presets, { ...presetValues(fields, presets.ribbed), ribs: 13 })).toBeNull();
    expect(activePreset(fields, presets, { ...presetValues(fields, presets.curvy), profile_points: [[0, 20], [0.3, 31], [0.6, 25], [1, 15]] })).toBeNull();
  });
});

describe("parsePresets", () => {
  it("keeps objects and drops everything else", () => {
    expect(parsePresets({ a: { height_mm: 5 }, b: 3, c: null, d: [1], e: {} })).toEqual({ a: { height_mm: 5 }, e: {} });
    expect(parsePresets(null)).toEqual({});
    expect(parsePresets([1])).toEqual({});
  });
});

describe("presets with parts", () => {
  const partFields = fieldsFromSchema({
    properties: {
      profile_points: {
        type: "array", widget: "profile_curve", minItems: 4, maxItems: 8, default: [[0, 30], [0.3, 36], [0.6, 32], [1, 24]],
        items: { prefixItems: [{ type: "number", minimum: 0, maximum: 1 }, { type: "number", minimum: 10, maximum: 45 }] },
      },
      parts: {
        type: "array", widget: "part_styles", curve_key: "profile_points", minItems: 3, maxItems: 7,
        default: [{ ribs: 0 }, { ribs: 0 }, { ribs: 0 }], items: { $ref: "#/$defs/P" },
      },
    },
    $defs: { P: { properties: { ribs: { type: "integer", default: 0, minimum: 0, maximum: 24 } } } },
  });

  it("gives a preset that adds points as many parts as the curve has stretches", () => {
    const five = [[0, 30], [0.2, 33], [0.4, 36], [0.7, 32], [1, 24]];
    const values = presetValues(partFields, { profile_points: five });
    expect(values.parts).toHaveLength(4);
  });

  it("keeps the parts a preset lists", () => {
    const parts = [{ ribs: 3 }, { ribs: 5 }, { ribs: 7 }];
    expect(presetValues(partFields, { parts }).parts).toEqual(parts);
  });
});
