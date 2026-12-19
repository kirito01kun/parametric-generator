// What the API's check endpoint answers, and small helpers to show it.

export type Severity = "error" | "warning";
export type Issue = { severity: Severity; code: string; message: string };

export type Measurements = {
  size_mm: [number, number, number];
  volume_cm3: number | null;
  triangles: number;
  bed_contact_mm2: number | null;
  min_wall_mm: number | null;
  overhang_area_mm2: number | null;
  overhang_worst_deg: number | null;
};

export type Report = { ok: boolean; summary: string; issues: Issue[]; measurements: Measurements };

export type Status = "passed" | "warnings" | "errors";

export function statusOf(report: Report): Status {
  if (report.issues.some((i) => i.severity === "error")) return "errors";
  return report.issues.length > 0 ? "warnings" : "passed";
}

const NA = "n/a";
const fixed = (n: number | null, digits: number, unit: string) => (n === null ? NA : `${n.toFixed(digits)} ${unit}`);

/** The numbers shown next to the checks, ready to print. */
export function measurementRows(m: Measurements): { label: string; value: string }[] {
  const [w, d, h] = m.size_mm;
  let overhang = NA;
  if (m.overhang_area_mm2 !== null) {
    overhang =
      m.overhang_area_mm2 === 0
        ? "None"
        : `${Math.round(m.overhang_area_mm2)} mm² (worst ${Math.round(m.overhang_worst_deg ?? 0)}°)`;
  }
  return [
    { label: "Size", value: `${w.toFixed(1)} × ${d.toFixed(1)} × ${h.toFixed(1)} mm` },
    { label: "Volume", value: fixed(m.volume_cm3, 1, "cm³") },
    { label: "Thinnest wall", value: fixed(m.min_wall_mm, 2, "mm") },
    { label: "Base contact", value: m.bed_contact_mm2 === null ? NA : `${Math.round(m.bed_contact_mm2)} mm²` },
    { label: "Overhangs", value: overhang },
    { label: "Triangles", value: m.triangles.toLocaleString("en-US") },
  ];
}

/** The file name a download should get: from the Content-Disposition header, else the fallback. */
export function filenameFromDisposition(header: string | null, fallback: string): string {
  const match = header?.match(/filename="?([^";]+)"?/i);
  return match ? match[1] : fallback;
}
