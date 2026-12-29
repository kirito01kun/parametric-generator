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

/** Rough print time, filament and cost for the active printer (null when the model is not a solid). */
export type Estimate = {
  printed_volume_cm3: number;
  filament_m: number;
  weight_g: number;
  time_min: number;
  cost: number | null;
  currency: string;
  layers: number;
  assumptions: {
    printer: string;
    material: string;
    nozzle_mm: number;
    layer_height_mm: number;
    perimeters: number;
    top_bottom_layers: number;
    infill_percent: number;
  };
};

/** A print-fit hint (supports, a better orientation, vase mode). Advice only: it never changes the result. */
export type Advice = { code: string; title: string; message: string; data?: Record<string, unknown> };

export type Report = {
  ok: boolean;
  summary: string;
  issues: Issue[];
  measurements: Measurements;
  estimate?: Estimate | null;
  advice?: Advice[];
  /** Check limits this generator sets itself instead of the general ones (for example a thinner wall for a cutting edge). */
  check_options?: Record<string, number | null>;
};

/** The generator's own check limits in words, so a loosened check is never silent. */
export function describeCheckOptions(options: Record<string, number | null> | undefined): string[] {
  if (!options) return [];
  const lines: string[] = [];
  if (options.min_wall_mm !== undefined && options.min_wall_mm !== null) lines.push(`walls down to ${options.min_wall_mm} mm`);
  if (options.overhang_limit_deg === null) lines.push("overhangs are not checked");
  else if (options.overhang_limit_deg !== undefined) lines.push(`overhangs up to ${options.overhang_limit_deg}°`);
  if (options.overhang_min_area_mm2 !== undefined && options.overhang_min_area_mm2 !== null) lines.push(`overhangs from ${options.overhang_min_area_mm2} mm² on`);
  if (options.min_bed_contact_mm2 !== undefined && options.min_bed_contact_mm2 !== null) lines.push(`a base of at least ${options.min_bed_contact_mm2} mm²`);
  return lines;
}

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

/** "45 min", "2 h 05 min". */
export function formatDuration(minutes: number): string {
  const m = Math.round(minutes);
  return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")} min`;
}

/** The estimate as rows to show, and the one-line description of what it assumes. Null without an estimate. */
export function estimateRows(e: Estimate | null | undefined): { rows: { label: string; value: string }[]; basis: string } | null {
  if (!e) return null;
  const a = e.assumptions;
  const rows = [
    { label: "Print time", value: `about ${formatDuration(e.time_min)}` },
    { label: "Filament", value: `${e.weight_g.toFixed(1)} g, ${e.filament_m.toFixed(2)} m` },
  ];
  if (e.cost !== null) rows.push({ label: "Material cost", value: `${e.cost.toFixed(2)} ${e.currency}` });
  const basis = `${a.material}, ${a.nozzle_mm} mm nozzle, ${a.layer_height_mm} mm layers, ${a.infill_percent}% infill, ${a.perimeters} wall lines`;
  return { rows, basis };
}
