// Turns a generator's JSON Schema (from GET /api/generators/{id}/schema) into form fields.
// Pure functions, no React: easy to test. Supported: number, integer, string with enum, boolean.

export type SchemaProperty = {
  type?: string;
  title?: string;
  description?: string;
  default?: unknown;
  minimum?: number;
  maximum?: number;
  enum?: unknown[];
};

export type ParamSchema = {
  title?: string;
  properties?: Record<string, SchemaProperty>;
};

export type Value = number | string | boolean;
export type Values = Record<string, Value>;

type Base = { key: string; label: string; hint: string };

export type NumberField = Base & {
  kind: "number";
  unit: string;
  min: number | null;
  max: number | null;
  step: number;
  integer: boolean;
  def: number;
};
export type ChoiceField = Base & { kind: "choice"; options: string[]; def: string };
export type ToggleField = Base & { kind: "toggle"; def: boolean };
export type UnsupportedField = Base & { kind: "unsupported" };
export type Field = NumberField | ChoiceField | ToggleField | UnsupportedField;

const UNITS: Record<string, string> = { mm: "mm", deg: "°", pct: "%", s: "s", g: "g" };

/** "base_radius_mm" -> { label: "Base radius", unit: "mm" } */
export function labelFor(key: string): { label: string; unit: string } {
  const parts = key.split("_").filter(Boolean);
  let unit = "";
  const last = parts[parts.length - 1];
  if (parts.length > 1 && last in UNITS) {
    unit = UNITS[last];
    parts.pop();
  }
  const text = parts.join(" ");
  return { label: text.charAt(0).toUpperCase() + text.slice(1), unit };
}

/** Slider/input step from the allowed range, so sliders feel right without per-field config. */
export function stepFor(min: number | null, max: number | null, integer: boolean): number {
  if (integer) return 1;
  if (min === null || max === null) return 0.1;
  const range = max - min;
  if (range <= 20) return 0.1;
  if (range <= 100) return 0.5;
  return 1;
}

export function decimalsOf(step: number): number {
  const text = String(step);
  return text.includes(".") ? text.split(".")[1].length : 0;
}

export function formatNumber(value: number, step: number): string {
  return value.toFixed(decimalsOf(step));
}

/** Parse what a person typed. Returns null for empty or non-numeric text. */
export function parseNumber(text: string): number | null {
  const trimmed = text.trim().replace(",", ".");
  if (trimmed === "") return null;
  const n = Number(trimmed);
  return Number.isFinite(n) ? n : null;
}

export function clampNumber(value: number, field: Pick<NumberField, "min" | "max" | "integer">): number {
  let v = field.integer ? Math.round(value) : value;
  if (field.min !== null) v = Math.max(field.min, v);
  if (field.max !== null) v = Math.min(field.max, v);
  return v;
}

/** Pull every number back inside its field's range (used when a new build volume lowers the maximums). */
export function clampValues(fields: Field[], values: Values): Values {
  const out: Values = { ...values };
  for (const f of fields) {
    const v = out[f.key];
    if (f.kind === "number" && typeof v === "number") out[f.key] = clampNumber(v, f);
  }
  return out;
}

export function isInRange(value: number, field: Pick<NumberField, "min" | "max">): boolean {
  return (field.min === null || value >= field.min) && (field.max === null || value <= field.max);
}

export function fieldsFromSchema(schema: ParamSchema): Field[] {
  return Object.entries(schema.properties ?? {}).map(([key, prop]): Field => {
    const { label, unit } = labelFor(key);
    const hint = prop.description ?? "";
    const base = { key, label, hint };

    if (Array.isArray(prop.enum) && prop.enum.every((o) => typeof o === "string")) {
      const options = prop.enum as string[];
      const def = typeof prop.default === "string" && options.includes(prop.default) ? prop.default : options[0];
      return { ...base, kind: "choice", options, def };
    }
    if (prop.type === "boolean") {
      return { ...base, kind: "toggle", def: prop.default === true };
    }
    if (prop.type === "number" || prop.type === "integer") {
      const integer = prop.type === "integer";
      const min = typeof prop.minimum === "number" ? prop.minimum : null;
      const max = typeof prop.maximum === "number" ? prop.maximum : null;
      const fallback = min ?? 0;
      const def = typeof prop.default === "number" ? prop.default : fallback;
      return { ...base, kind: "number", unit, min, max, step: stepFor(min, max, integer), integer, def };
    }
    return { ...base, kind: "unsupported" };
  });
}

export function defaultValues(fields: Field[]): Values {
  const values: Values = {};
  for (const f of fields) if (f.kind !== "unsupported") values[f.key] = f.def;
  return values;
}

export function isDefault(fields: Field[], values: Values): boolean {
  return fields.every((f) => f.kind === "unsupported" || values[f.key] === f.def);
}
