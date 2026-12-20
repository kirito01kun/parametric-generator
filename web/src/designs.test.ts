import { describe, expect, it } from "vitest";
import { activeDesign, checkName, parseDesigns, savedDay, type Design } from "./designs";
import { fieldsFromSchema } from "./schema";

const fields = fieldsFromSchema({
  properties: {
    profile: { type: "string", enum: ["bulb", "cylinder"], default: "bulb" },
    height_mm: { type: "number", default: 80, minimum: 40, maximum: 170 },
    ribs: { type: "integer", default: 0, minimum: 0, maximum: 24 },
  },
});

const design = (id: string, values: Design["values"]): Design => ({
  id, name: id, generator_version: "0.4.0", saved: "2026-12-20T17:09:00+00:00", outdated: false, values,
});

describe("parseDesigns", () => {
  it("keeps well-formed designs and drops the rest", () => {
    const out = parseDesigns([
      { id: "a", name: "A", generator_version: "0.4.0", saved: "2026-12-20T17:09:00+00:00", outdated: true, values: { ribs: 3 } },
      { id: "b", name: "B", values: {} },
      { id: 5, name: "bad id", values: {} },
      { id: "c", name: "no values" },
      { id: "d", name: "array values", values: [1] },
      null,
      "text",
    ]);
    expect(out.map((d) => d.id)).toEqual(["a", "b"]);
    expect(out[0].outdated).toBe(true);
    expect(out[1]).toMatchObject({ generator_version: "", saved: "", outdated: false });
  });
  it("answers an empty list for anything that is not a list", () => {
    expect(parseDesigns({})).toEqual([]);
    expect(parseDesigns(null)).toEqual([]);
  });
});

describe("activeDesign", () => {
  const designs = [design("tall", { height_mm: 120, ribs: 6 }), design("plain", { height_mm: 80, ribs: 0, profile: "bulb" })];
  it("finds the design the values equal, counting unmentioned settings as defaults", () => {
    expect(activeDesign(fields, designs, { profile: "bulb", height_mm: 120, ribs: 6 })).toBe("tall");
    expect(activeDesign(fields, designs, { profile: "bulb", height_mm: 80, ribs: 0 })).toBe("plain");
  });
  it("is null when one setting differs", () => {
    expect(activeDesign(fields, designs, { profile: "cylinder", height_mm: 120, ribs: 6 })).toBeNull();
    expect(activeDesign(fields, designs, { profile: "bulb", height_mm: 121, ribs: 6 })).toBeNull();
  });
  it("is null without designs", () => expect(activeDesign(fields, [], { profile: "bulb", height_mm: 80, ribs: 0 })).toBeNull());
});

describe("checkName", () => {
  it("collapses spaces", () => expect(checkName("  My   vase ")).toEqual({ ok: true, name: "My vase" }));
  it("asks for a name", () => expect(checkName("   ")).toEqual({ ok: false, reason: "Give the design a name." }));
  it("limits the length", () => {
    expect(checkName("x".repeat(60)).ok).toBe(true);
    expect(checkName("x".repeat(61))).toEqual({ ok: false, reason: "Use at most 60 characters." });
  });
});

describe("savedDay", () => {
  it("writes the day", () => expect(savedDay("2026-12-20T17:09:00+00:00")).toBe("20 Dec 2026"));
  it("is empty for nothing or nonsense", () => {
    expect(savedDay("")).toBe("");
    expect(savedDay("yesterday-ish")).toBe("");
  });
});
