import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { Report } from "../report";
import ChecksPanel from "./ChecksPanel";

const report: Report = {
  ok: true,
  summary: "1 warning",
  issues: [{ severity: "warning", code: "overhang", message: "120 mm2 overhangs more than 45 degrees." }],
  measurements: {
    size_mm: [84, 84, 80],
    volume_cm3: 40.9,
    triangles: 31104,
    bed_contact_mm2: 3845.7,
    min_wall_mm: 1.51,
    overhang_area_mm2: 120,
    overhang_worst_deg: 62,
  },
};

describe("ChecksPanel advice", () => {
  const withAdvice: Report = {
    ...report,
    advice: [
      { code: "supports", title: "Supports needed", message: "1178 mm² leans out more than 45° from vertical." },
      { code: "orientation", title: "Print it upside down", message: "Printed upside down it needs about 0.0 g of support." },
    ],
  };

  it("lists each hint with its title and says advice never blocks an export", () => {
    const html = renderToStaticMarkup(<ChecksPanel state={{ status: "ready", report: withAdvice }} hasGenerator />);
    expect(html).toContain("Print advice");
    expect(html).toContain("Supports needed</strong>");
    expect(html).toContain("Print it upside down");
    expect(html).toContain("never blocks an export");
  });

  it("shows no advice block when there is none", () => {
    expect(renderToStaticMarkup(<ChecksPanel state={{ status: "ready", report }} hasGenerator />)).not.toContain("Print advice");
    expect(renderToStaticMarkup(<ChecksPanel state={{ status: "ready", report: { ...report, advice: [] } }} hasGenerator />)).not.toContain("Print advice");
  });
});

describe("ChecksPanel estimate", () => {
  const withEstimate: Report = {
    ...report,
    estimate: {
      printed_volume_cm3: 16.56, filament_m: 6.89, weight_g: 20.5, time_min: 80, cost: null, currency: "USD", layers: 200,
      assumptions: { printer: "Generic", material: "PLA", nozzle_mm: 0.4, layer_height_mm: 0.2, perimeters: 2, top_bottom_layers: 4, infill_percent: 15 },
    },
  };

  it("shows the rough estimate and says it is one", () => {
    const html = renderToStaticMarkup(<ChecksPanel state={{ status: "ready", report: withEstimate }} hasGenerator />);
    expect(html).toContain("Print estimate");
    expect(html).toContain("about 1 h 20 min");
    expect(html).toContain("20.5 g, 6.89 m");
    expect(html).toContain("Rough estimate for PLA");
    expect(html).not.toContain("Material cost");
  });

  it("leaves the estimate out when there is none", () => {
    const html = renderToStaticMarkup(<ChecksPanel state={{ status: "ready", report }} hasGenerator />);
    expect(html).not.toContain("Print estimate");
  });
});

describe("ChecksPanel", () => {
  it("shows the summary, the issue with its severity word, and the measurements", () => {
    const html = renderToStaticMarkup(<ChecksPanel state={{ status: "ready", report }} hasGenerator />);
    expect(html).toContain("1 warning");
    expect(html).toContain("Warning</span>");
    expect(html).toContain("120 mm2 overhangs");
    expect(html).toContain("Thinnest wall");
    expect(html).toContain("1.51 mm");
  });

  it("keeps the last report visible, dimmed, while it checks again", () => {
    const html = renderToStaticMarkup(<ChecksPanel state={{ status: "loading", report }} hasGenerator />);
    expect(html).toContain("Checking…");
    expect(html).toContain("checks--stale");
    expect(html).toContain("1 warning");
  });

  it("explains an error with the message and no stale numbers when there is no report", () => {
    const html = renderToStaticMarkup(
      <ChecksPanel state={{ status: "error", message: "height_mm: Input should be at most 170", report: null }} hasGenerator />,
    );
    expect(html).toContain("height_mm: Input should be at most 170");
    expect(html).not.toContain("Thinnest wall");
  });

  it("asks for a generator when none is picked", () => {
    const html = renderToStaticMarkup(<ChecksPanel state={{ status: "idle", report: null }} hasGenerator={false} />);
    expect(html).toContain("Not checked yet");
  });
});

describe("ChecksPanel and a generator's own check limits", () => {
  it("says which limits are not the general ones", () => {
    const html = renderToStaticMarkup(<ChecksPanel state={{ status: "ready", report: { ...report, check_options: { min_wall_mm: 0.48 } } }} hasGenerator />);
    expect(html).toContain("checked with its own limits: walls down to 0.48 mm");
  });
  it("says nothing when the general limits apply", () => {
    const html = renderToStaticMarkup(<ChecksPanel state={{ status: "ready", report: { ...report, check_options: {} } }} hasGenerator />);
    expect(html).not.toContain("own limits");
  });
});
