import { describe, expect, it } from "vitest";
import { filenameFromDisposition, measurementRows, statusOf, type Measurements, type Report } from "./report";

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
