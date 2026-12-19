import { describe, expect, it } from "vitest";
import { decodeMesh, sizeOf } from "./mesh";

/** One triangle, built the same way the API packs it. */
function packet(vertices: number[], indices: number[]): ArrayBuffer {
  const buffer = new ArrayBuffer(8 + vertices.length * 4 + indices.length * 4);
  const view = new DataView(buffer);
  view.setUint32(0, vertices.length / 3, true);
  view.setUint32(4, indices.length / 3, true);
  vertices.forEach((v, i) => view.setFloat32(8 + i * 4, v, true));
  indices.forEach((v, i) => view.setUint32(8 + vertices.length * 4 + i * 4, v, true));
  return buffer;
}

const TRIANGLE = [0, 0, 0, 10, 0, 0, 0, 20, 30];

describe("decodeMesh", () => {
  it("reads positions, indices and bounds", () => {
    const mesh = decodeMesh(packet(TRIANGLE, [0, 1, 2]));
    expect(Array.from(mesh.positions)).toEqual(TRIANGLE);
    expect(Array.from(mesh.indices)).toEqual([0, 1, 2]);
    expect(mesh.min).toEqual([0, 0, 0]);
    expect(mesh.max).toEqual([10, 20, 30]);
    expect(sizeOf(mesh)).toEqual([10, 20, 30]);
  });

  it("carries the print box it was built for", () => {
    expect(decodeMesh(packet(TRIANGLE, [0, 1, 2])).bed).toEqual([180, 150, 100]);
    expect(decodeMesh(packet(TRIANGLE, [0, 1, 2]), [100, 150, 180]).bed).toEqual([100, 150, 180]);
  });

  it("rejects data that is too short", () => {
    expect(() => decodeMesh(new ArrayBuffer(4))).toThrow(/too short/);
  });

  it("rejects data whose length does not match the header", () => {
    const good = packet(TRIANGLE, [0, 1, 2]);
    expect(() => decodeMesh(good.slice(0, good.byteLength - 4))).toThrow(/damaged/);
  });

  it("rejects an index that points past the last vertex", () => {
    expect(() => decodeMesh(packet(TRIANGLE, [0, 1, 3]))).toThrow(/damaged/);
  });

  it("rejects an empty mesh", () => {
    expect(() => decodeMesh(packet([], []))).toThrow(/no geometry/);
  });
});
