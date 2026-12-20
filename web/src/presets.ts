// Presets: named parameter sets from generators/<id>/presets.json. A preset lists only the values it
// changes; everything else is the generator's default. Pure functions, no React: easy to test.
import { normalizeLinkedParts } from "./parts";
import { defaultValues, sameValue, type Field, type Values } from "./schema";

export type Presets = Record<string, Values>;

/** "twisted-tulip" -> "Twisted tulip" */
export function presetLabel(name: string): string {
  const text = name.replace(/[-_]+/g, " ").trim();
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** What the form shows after picking a preset: the defaults with the preset's values on top. */
export function presetValues(fields: Field[], preset: Values): Values {
  const values = defaultValues(fields);
  for (const f of fields) {
    if (f.kind !== "unsupported" && f.key in preset) values[f.key] = preset[f.key];
  }
  return normalizeLinkedParts(fields, values); // a preset that changes the points may leave the parts at the default count
}

/** The preset the current values equal (settings that are not in the preset count as their defaults), if any. */
export function activePreset(fields: Field[], presets: Presets, values: Values): string | null {
  for (const [name, preset] of Object.entries(presets)) {
    const wanted = presetValues(fields, preset);
    if (fields.every((f) => f.kind === "unsupported" || sameValue(values[f.key], wanted[f.key]))) return name;
  }
  return null;
}

/** Keeps the entries that are objects; anything else from the API is dropped. */
export function parsePresets(json: unknown): Presets {
  if (typeof json !== "object" || json === null || Array.isArray(json)) return {};
  const out: Presets = {};
  for (const [name, preset] of Object.entries(json)) {
    if (typeof preset === "object" && preset !== null && !Array.isArray(preset)) out[name] = preset as Values;
  }
  return out;
}
