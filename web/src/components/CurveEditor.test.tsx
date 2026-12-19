import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { CurveField } from "../schema";
import CurveEditor from "./CurveEditor";

const field: CurveField = {
  key: "profile_points",
  label: "Profile points",
  hint: "",
  showWhen: null,
  kind: "curve",
  def: [[0, 35], [0.25, 41.5], [0.5, 40.5], [0.75, 32.5], [1, 22]],
  minPoints: 4,
  maxPoints: 8,
  rMin: 10,
  rMax: 45,
  scaleKey: "height_mm",
};

const render = (props: Partial<Parameters<typeof CurveEditor>[0]> = {}) =>
  renderToStaticMarkup(<CurveEditor field={field} value={undefined} onChange={() => {}} {...props} />);

describe("CurveEditor", () => {
  it("draws one handle per point and a row for each in the table", () => {
    const html = render();
    expect(html.match(/role="slider"/g)).toHaveLength(5);
    expect(html.match(/<tr/g)).toHaveLength(6); // header + 5 points
    expect(html).toContain("Point 1 of 5, base");
    expect(html).toContain("Point 5 of 5, top");
  });

  it("gives every handle a spoken value", () => {
    expect(render()).toContain("radius 41.5 mm at height 25.0 %");
  });

  it("shows heights in mm when it knows the vase height, and in % when it does not", () => {
    expect(render({ scale: 120 })).toContain("radius 41.5 mm at height 30.0 mm");
    expect(render({ scale: 120 })).toContain("Height (mm)");
    expect(render()).toContain("Height (%)");
  });

  it("draws what it is given instead of the default", () => {
    const html = render({ value: [[0, 20], [0.4, 30], [0.7, 25], [1, 15]] });
    expect(html.match(/role="slider"/g)).toHaveLength(4);
    expect(html).toContain("radius 30.0 mm");
  });

  it("never offers Remove for the base or the top, nor when at the minimum number of points", () => {
    const bodyRows = (html: string) => html.split("<tr").slice(2); // after the header row
    const five = bodyRows(render());
    expect(five[0]).toMatch(/<button[^>]*disabled/);
    expect(five[1]).not.toMatch(/<button[^>]*disabled/);
    expect(five[3]).not.toMatch(/<button[^>]*disabled/);
    expect(five[4]).toMatch(/<button[^>]*disabled/);
    for (const row of bodyRows(render({ value: [[0, 20], [0.4, 30], [0.7, 25], [1, 15]] }))) {
      expect(row).toMatch(/<button[^>]*disabled/);
    }
  });

  it("offers Reset curve only when the curve is not the default", () => {
    expect(render()).toMatch(/<button[^>]*disabled=""[^>]*>Reset curve/);
    expect(render({ value: [[0, 20], [0.4, 30], [0.7, 25], [1, 15]] })).not.toMatch(/<button[^>]*disabled=""[^>]*>Reset curve/);
  });

  it("disables Add point at the maximum number of points", () => {
    const eight = Array.from({ length: 8 }, (_, i) => [i / 7, 30]);
    expect(render({ value: eight })).toMatch(/<button[^>]*disabled=""[^>]*>Add point/);
    expect(render()).not.toMatch(/<button[^>]*disabled=""[^>]*>Add point/);
  });

  it("explains the keyboard controls", () => {
    expect(render()).toContain("arrow keys");
  });
});
