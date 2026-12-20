// Saved designs: the person's own named sets of settings (designs/<generator>/<id>.json on the API side).
// Pure functions, no React. A design stores every setting; applying it is "defaults + its values", like a preset.
import { presetValues } from "./presets";
import { sameValue, type Field, type Values } from "./schema";

export type Design = {
  id: string;
  name: string;
  generator_version: string;
  saved: string;
  /** True when it was saved with another version of the generator: it may look different now. */
  outdated: boolean;
  values: Values;
};

export const MAX_NAME_CHARS = 60;

/** Keeps the entries that look like designs; anything else from the API is dropped. */
export function parseDesigns(json: unknown): Design[] {
  if (!Array.isArray(json)) return [];
  const out: Design[] = [];
  for (const d of json) {
    if (typeof d !== "object" || d === null) continue;
    const r = d as Record<string, unknown>;
    if (typeof r.id !== "string" || typeof r.name !== "string") continue;
    if (typeof r.values !== "object" || r.values === null || Array.isArray(r.values)) continue;
    out.push({
      id: r.id,
      name: r.name,
      generator_version: typeof r.generator_version === "string" ? r.generator_version : "",
      saved: typeof r.saved === "string" ? r.saved : "",
      outdated: r.outdated === true,
      values: r.values as Values,
    });
  }
  return out;
}

/** The design the current values equal (settings it does not mention count as their defaults), if any. */
export function activeDesign(fields: Field[], designs: Design[], values: Values): string | null {
  for (const design of designs) {
    const wanted = presetValues(fields, design.values);
    if (fields.every((f) => f.kind === "unsupported" || sameValue(values[f.key], wanted[f.key]))) return design.id;
  }
  return null;
}

/** The name as the API will store it (spaces collapsed), or why it cannot be used. */
export function checkName(raw: string): { ok: true; name: string } | { ok: false; reason: string } {
  const name = raw.split(/\s+/).filter(Boolean).join(" ");
  if (name === "") return { ok: false, reason: "Give the design a name." };
  if (name.length > MAX_NAME_CHARS) return { ok: false, reason: `Use at most ${MAX_NAME_CHARS} characters.` };
  return { ok: true, name };
}

/** "20 Dec 2026" from the saved timestamp; empty when it is missing or unreadable. */
export function savedDay(saved: string): string {
  const t = Date.parse(saved);
  if (Number.isNaN(t)) return "";
  return new Date(t).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
}
