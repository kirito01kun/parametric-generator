import { describe, expect, it } from "vitest";
import { describeCheckOptions, estimateRows, filenameFromDisposition, formatDuration, measurementRows, statusOf, type Estimate, type Measurements, type Report } from "./report";

const measurements: Measurements = {
  size_mm: [84.06, 84.06, 80],
  volume_cm3: 40.92,
  triangles: 31104,
  bed_contact_mm2: 3845.7,
  min_wall_mm: 1.514,
  overhang_area_mm2: 0,
  overhang_worst_deg: 0,
};

const report = (issues: Report["issues"]): Report => ({ ok: !issues.some((i) => i.severity === "error"), summary: "", issues, measurements });

describe("statusOf", () => {
  it("is passed without issues", () => expect(statusOf(report([]))).toBe("passed"));
  it("is warnings with only warnings", () =>
    expect(statusOf(report([{ severity: "warning", code: "overhang", message: "x" }]))).toBe("warnings"));
  it("is errors as soon as one error exists", () =>
    expect(
      statusOf(report([{ severity: "warning", code: "a", message: "x" }, { severity: "error", code: "b", message: "y" }])),
    ).toBe("errors"));
});

describe("measurementRows", () => {
  it("formats the numbers for people", () => {
    const rows = Object.fromEntries(measurementRows(measurements).map((r) => [r.label, r.value]));
    expect(rows["Size"]).toBe("84.1 × 84.1 × 80.0 mm");
    expect(rows["Volume"]).toBe("40.9 cm³");
    expect(rows["Thinnest wall"]).toBe("1.51 mm");
    expect(rows["Base contact"]).toBe("3846 mm²");
    expect(rows["Overhangs"]).toBe("None");
    expect(rows["Triangles"]).toBe("31,104");
  });

  it("says n/a for what could not be measured and reports overhangs when present", () => {
    const rows = Object.fromEntries(
      measurementRows({ ...measurements, volume_cm3: null, min_wall_mm: null, bed_contact_mm2: null, overhang_area_mm2: 120.4, overhang_worst_deg: 62.3 }).map(
        (r) => [r.label, r.value],
      ),
    );
    expect(rows["Volume"]).toBe("n/a");
    expect(rows["Thinnest wall"]).toBe("n/a");
    expect(rows["Base contact"]).toBe("n/a");
    expect(rows["Overhangs"]).toBe("120 mm² (worst 62°)");
  });
});

describe("filenameFromDisposition", () => {
  it("reads a quoted name", () => expect(filenameFromDisposition('attachment; filename="vase-948f41f1.stl"', "x.stl")).toBe("vase-948f41f1.stl"));
  it("falls back when there is no header", () => expect(filenameFromDisposition(null, "model.stl")).toBe("model.stl"));
});

const estimate: Estimate = {
  printed_volume_cm3: 16.56,
  filament_m: 6.89,
  weight_g: 20.5,
  time_min: 80,
  cost: null,
  currency: "USD",
  layers: 200,
  assumptions: { printer: "Generic", material: "PLA", nozzle_mm: 0.4, layer_height_mm: 0.2, perimeters: 2, top_bottom_layers: 4, infill_percent: 15 },
};

describe("estimateRows", () => {
  it("formats time, filament and says what it assumes", () => {
    const out = estimateRows(estimate)!;
    expect(out.rows).toEqual([
      { label: "Print time", value: "about 1 h 20 min" },
      { label: "Filament", value: "20.5 g, 6.89 m" },
    ]);
    expect(out.basis).toBe("PLA, 0.4 mm nozzle, 0.2 mm layers, 15% infill, 2 wall lines");
  });
  it("adds the cost only when a price is set", () => {
    expect(estimateRows({ ...estimate, cost: 6.4, currency: "MAD" })!.rows[2]).toEqual({ label: "Material cost", value: "6.40 MAD" });
  });
  it("is null without an estimate", () => {
    expect(estimateRows(null)).toBeNull();
    expect(estimateRows(undefined)).toBeNull();
  });
});

describe("formatDuration", () => {
  it("uses minutes below an hour and hours with two-digit minutes above", () => {
    expect(formatDuration(45)).toBe("45 min");
    expect(formatDuration(60)).toBe("1 h 00 min");
    expect(formatDuration(125)).toBe("2 h 05 min");
  });
});

describe("describeCheckOptions", () => {
  it("says nothing when the generator uses the general limits", () => {
    expect(describeCheckOptions(undefined)).toEqual([]);
    expect(describeCheckOptions({})).toEqual([]);
  });
  it("names every limit the generator changed", () => {
    expect(describeCheckOptions({ min_wall_mm: 0.48 })).toEqual(["walls down to 0.48 mm"]);
    expect(describeCheckOptions({ overhang_limit_deg: null })).toEqual(["overhangs are not checked"]);
    expect(describeCheckOptions({ overhang_limit_deg: 60, min_bed_contact_mm2: 30 })).toEqual(["overhangs up to 60°", "a base of at least 30 mm²"]);
  });
});
