// Reads the binary mesh sent by POST /api/generators/{id}/preview (format: api/preview.py).
// Pure functions, no React or three.js: easy to test. Assumes a little-endian machine (all browsers).

import { DEFAULT_BED_MM } from "./bed";

export type Vec3 = [number, number, number];

export type Mesh = {
  positions: Float32Array; // x, y, z per vertex, in mm, Z up
  indices: Uint32Array; // three vertex indices per triangle
  min: Vec3;
  max: Vec3;
  bed: Vec3; // print box (X, Y, Z in mm) the preview was built for
};

const HEADER_BYTES = 8;

export function decodeMesh(buffer: ArrayBuffer, bed: Vec3 = DEFAULT_BED_MM): Mesh {
  if (buffer.byteLength < HEADER_BYTES) throw new Error("Preview data is too short");
  const view = new DataView(buffer);
  const vertexCount = view.getUint32(0, true);
  const triangleCount = view.getUint32(4, true);
  const trianglesAt = HEADER_BYTES + vertexCount * 12;
  if (buffer.byteLength !== trianglesAt + triangleCount * 12) throw new Error("Preview data is damaged");
  if (vertexCount === 0 || triangleCount === 0) throw new Error("Preview has no geometry");

  const positions = new Float32Array(buffer, HEADER_BYTES, vertexCount * 3);
  const indices = new Uint32Array(buffer, trianglesAt, triangleCount * 3);
  for (let i = 0; i < indices.length; i++) {
    if (indices[i] >= vertexCount) throw new Error("Preview data is damaged");
  }

  const min: Vec3 = [Infinity, Infinity, Infinity];
  const max: Vec3 = [-Infinity, -Infinity, -Infinity];
  for (let i = 0; i < positions.length; i += 3) {
    for (let axis = 0; axis < 3; axis++) {
      const v = positions[i + axis];
      if (v < min[axis]) min[axis] = v;
      if (v > max[axis]) max[axis] = v;
    }
  }
  return { positions, indices, min, max, bed };
}

/** Width, depth and height of the mesh in mm. */
export function sizeOf(mesh: Mesh): Vec3 {
  return [mesh.max[0] - mesh.min[0], mesh.max[1] - mesh.min[1], mesh.max[2] - mesh.min[2]];
}
