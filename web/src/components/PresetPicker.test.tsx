import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { defaultValues, fieldsFromSchema } from "../schema";
import { presetValues } from "../presets";
import PresetPicker from "./PresetPicker";

const fields = fieldsFromSchema({
  properties: {
    height_mm: { type: "number", default: 80, minimum: 40, maximum: 170 },
    ribs: { type: "integer", default: 0, minimum: 0, maximum: 24 },
  },
});
const presets = { classic: {}, "twisted-tulip": { height_mm: 90, ribs: 8 } };

const render = (props: Partial<Parameters<typeof PresetPicker>[0]> = {}) =>
  renderToStaticMarkup(
    <PresetPicker generatorId="vase" state={{ status: "ready", presets }} fields={fields} values={defaultValues(fields)} onApply={() => {}} onRetry={() => {}} {...props} />,
  );

describe("PresetPicker", () => {
  it("lists every preset with a readable name and its picture", () => {
    const html = render();
    expect(html).toContain("Classic");
    expect(html).toContain("Twisted tulip");
    expect(html).toContain("/api/generators/vase/presets/twisted-tulip/image");
    expect(html.match(/<img/g)).toHaveLength(2);
  });

  it("marks the preset that matches the settings", () => {
    const html = render({ values: presetValues(fields, presets["twisted-tulip"]) });
    expect(html).toMatch(/aria-pressed="true"[^>]*>(?:(?!<button).)*Twisted tulip/s);
    expect(html).toContain("Showing the Twisted tulip preset.");
  });

  it("says so when the settings match no preset", () => {
    expect(render({ values: { height_mm: 91, ribs: 8 } })).toContain("Custom settings: no preset matches.");
  });

  it("disables the buttons until the settings form has loaded", () => {
    const html = render({ fields: null });
    expect(html.match(/<button[^>]*disabled/g)).toHaveLength(2);
    expect(html).not.toContain("presets__status");
  });

  it("shows a helpful message in every state without presets", () => {
    expect(render({ generatorId: null, state: { status: "idle" } })).toContain("Ready-made settings appear");
    expect(render({ state: { status: "loading" } })).toContain("Loading presets");
    expect(render({ state: { status: "error" } })).toContain("Can&#x27;t load the presets");
    expect(render({ state: { status: "ready", presets: {} } })).toContain("No presets yet");
  });
});
