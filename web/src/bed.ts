// The printer's build volume in millimetres (X, Y, Z). The API says which variant a preview used
// (header X-Print-Box-Mm, see api/main.py); this default only covers a missing or damaged header.
import type { Vec3 } from "./mesh";

export const DEFAULT_BED_MM: Vec3 = [180, 150, 100];

/** "100,150,180" -> [100, 150, 180]; anything else gives the default. */
export function parsePrintBox(header: string | null): Vec3 {
  const parts = (header ?? "").split(",").map((p) => Number(p.trim()));
  if (parts.length !== 3 || !parts.every((n) => Number.isFinite(n) && n > 0)) return DEFAULT_BED_MM;
  return [parts[0], parts[1], parts[2]];
}
