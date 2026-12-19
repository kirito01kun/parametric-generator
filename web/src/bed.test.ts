import { describe, expect, it } from "vitest";
import { DEFAULT_BED_MM, parsePrintBox } from "./bed";

describe("parsePrintBox", () => {
  it("reads the header the API sends", () => {
    expect(parsePrintBox("100,150,180")).toEqual([100, 150, 180]);
    expect(parsePrintBox("180, 150, 100")).toEqual([180, 150, 100]);
  });

  it("falls back to the default for a missing or damaged header", () => {
    for (const bad of [null, "", "1,2", "1,2,3,4", "a,b,c", "0,150,100", "-1,2,3"]) {
      expect(parsePrintBox(bad)).toEqual(DEFAULT_BED_MM);
    }
  });
});
