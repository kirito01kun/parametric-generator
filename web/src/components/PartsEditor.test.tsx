import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { fieldsFromSchema, type PartsField } from "../schema";
import CurveEditor from "./CurveEditor";
import PartsEditor from "./PartsEditor";

const field = fieldsFromSchema({
  properties: {
    parts: {
      type: "array", widget: "part_styles", curve_key: "profile_points", minItems: 3, maxItems: 7,
      description: "Surface settings of each part",
      default: [{ ribs: 0 }, { ribs: 4 }, { ribs: 8 }],
      items: { $ref: "#/$defs/P" },
    },
  },
  $defs: { P: { properties: { ribs: { type: "integer", default: 0, minimum: 0, maximum: 24 } } } },
})[0] as PartsField;

const POINTS = [[0, 30], [0.25, 36], [0.6, 32], [1, 24]];

const render = (props: Partial<Parameters<typeof PartsEditor>[0]> = {}) =>
  renderToStaticMarkup(
    <PartsEditor
      field={field}
      value={undefined}
      points={POINTS}
      heightMm={100}
      selected={0}
      onSelect={() => {}}
      onChange={() => {}}
      renderField={(f, v) => <span data-field={f.key}>{String(v)}</span>}
      {...props}
    />,
  );

describe("PartsEditor", () => {
  it("has one numbered tab per part, with its height range for a screen reader", () => {
    const html = render();
    expect(html.match(/role="tab"/g)).toHaveLength(3);
    expect(html).toContain('aria-label="Part 1, 0 to 25 mm high"');
    expect(html).toContain('aria-label="Part 3, 60 to 100 mm high"');
  });

  it("shows only the selected part's settings", () => {
    const html = render({ selected: 1 });
    expect(html).toContain("Part 2 of 3");
    expect(html).toContain("25 to 60 mm high");
    expect(html).toContain('data-field="ribs">4<');
    expect(html.match(/aria-selected="true"/g)).toHaveLength(1);
  });

  it("uses percent when it does not know the height", () => {
    expect(render({ heightMm: undefined })).toContain("25 to 60 % of the height");
  });

  it("keeps a selection that is too high inside the parts", () => {
    expect(render({ selected: 9 })).toContain("Part 3 of 3");
  });

  it("lets only the selected tab be reached with Tab", () => {
    const html = render({ selected: 2 });
    expect(html.match(/tabindex="0"/g)).toHaveLength(1);
    expect(html.match(/tabindex="-1"/g)).toHaveLength(2);
  });

  it("can copy to all parts only when there is more than one", () => {
    expect(render()).not.toMatch(/<button[^>]*disabled=""[^>]*>Copy to all parts/);
    expect(render({ value: [{ ribs: 1 }] })).toMatch(/<button[^>]*disabled=""[^>]*>Copy to all parts/);
  });
});

describe("CurveEditor with parts", () => {
  const curve = {
    key: "profile_points", label: "Profile points", hint: "", showWhen: null, kind: "curve" as const,
    def: POINTS, minPoints: 4, maxPoints: 8, rMin: 10, rMax: 45, scaleKey: "height_mm",
  };
  const render2 = (segments?: { selected: number; onSelect: (i: number) => void }) =>
    renderToStaticMarkup(<CurveEditor field={curve} value={undefined} segments={segments} onChange={() => {}} />);

  it("shows one numbered, clickable band per part and marks the selected one", () => {
    const html = render2({ selected: 1, onSelect: () => {} });
    expect(html.match(/class="curve__band/g)).toHaveLength(3);
    expect(html.match(/curve__band--selected/g)).toHaveLength(1);
    expect(html).toContain("Click a numbered band");
  });

  it("has no bands while the vase is styled as a whole", () => {
    const html = render2();
    expect(html).not.toContain("curve__band");
    expect(html).not.toContain("Click a numbered band");
  });
});
