import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import type { Design } from "../designs";
import { fieldsFromSchema } from "../schema";
import type { Designs, DesignsState } from "../useDesigns";
import DesignsPanel from "./DesignsPanel";

const fields = fieldsFromSchema({
  properties: { height_mm: { type: "number", default: 80, minimum: 40, maximum: 170 }, ribs: { type: "integer", default: 0, minimum: 0, maximum: 24 } },
});

const tall: Design = { id: "tall", name: "Tall vase", generator_version: "0.4.0", saved: "2026-12-20T17:09:00+00:00", outdated: false, values: { height_mm: 120, ribs: 6 } };
const old: Design = { ...tall, id: "old", name: "Old one", generator_version: "0.3.0", outdated: true, values: { height_mm: 60, ribs: 0 } };

const make = (state: DesignsState, extra: Partial<Designs> = {}): Designs => ({
  state, notice: null, busy: false, retry: vi.fn(),
  save: vi.fn(async () => true), replace: vi.fn(async () => true), rename: vi.fn(async () => true), remove: vi.fn(async () => true),
  ...extra,
});

const render = (designs: Designs, values = { height_mm: 80, ribs: 0 }, f: typeof fields | null = fields) =>
  renderToStaticMarkup(<DesignsPanel generatorId="vase" designs={designs} fields={f} values={values} onApply={() => {}} />);

describe("DesignsPanel", () => {
  it("explains the empty state and still offers to save", () => {
    const html = render(make({ status: "ready", designs: [] }));
    expect(html).toContain("No saved designs yet");
    expect(html).toContain("Save the current settings as");
    expect(html).toContain("Name of the design");
  });

  it("lists designs with their day, and marks the one that matches the current settings", () => {
    const html = render(make({ status: "ready", designs: [tall, old] }), { height_mm: 120, ribs: 6 });
    expect(html).toContain("Tall vase");
    expect(html).toContain("20 Dec 2026");
    expect(html).toContain('aria-pressed="true"');
    expect(html).toContain("Showing your design “Tall vase”.");
  });

  it("warns about a design saved with an older generator version", () => {
    expect(render(make({ status: "ready", designs: [old] }))).toContain("saved with an older version (v0.3.0)");
  });

  it("says when the settings match no design", () => {
    expect(render(make({ status: "ready", designs: [tall] }))).toContain("Settings differ from every saved design.");
  });

  it("offers Update, Rename and Delete for each design, and disables Update for the current one", () => {
    const html = render(make({ status: "ready", designs: [tall] }), { height_mm: 120, ribs: 6 });
    expect(html).toContain("Rename");
    expect(html).toContain("Delete");
    expect(html).toMatch(/<button[^>]*disabled=""[^>]*>Update<\/button>/);
  });

  it("cannot save or apply before the form's settings have loaded", () => {
    const html = render(make({ status: "ready", designs: [tall] }), {} as never, null);
    expect(html).toMatch(/<button[^>]*disabled=""[^>]*type="submit"|<button[^>]*type="submit"[^>]*disabled=""/);
    expect(html).toMatch(/design__apply"[^>]*disabled=""|disabled=""[^>]*class="design__apply"/);
  });

  it("shows loading, error with retry, and idle states", () => {
    expect(render(make({ status: "loading" }))).toContain("Loading your designs…");
    const err = render(make({ status: "error" }));
    expect(err).toContain("Can&#x27;t load your designs");
    expect(err).toContain("Try again");
    expect(render(make({ status: "idle" }))).toContain("No designs to show");
  });

  it("shows an error notice as an alert and a success notice as a status", () => {
    const bad = render(make({ status: "ready", designs: [] }, { notice: { kind: "error", text: "height_mm: too tall" } }));
    expect(bad).toContain('role="alert"');
    expect(bad).toContain("height_mm: too tall");
    const good = render(make({ status: "ready", designs: [] }, { notice: { kind: "ok", text: "Saved “A”." } }));
    expect(good).toContain('role="status"');
  });
});
