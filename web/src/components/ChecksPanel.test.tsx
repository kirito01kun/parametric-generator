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
