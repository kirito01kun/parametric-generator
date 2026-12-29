// Turns a generator's JSON Schema (from GET /api/generators/{id}/schema) into form fields.
// Pure functions, no React: easy to test. Supported: number, integer, string with enum, boolean, and the
// profile curve (an array of [height, radius] points with widget "profile_curve") and the part styles (a list of
// small objects, one per stretch of the curve, with widget "part_styles").

export type SchemaProperty = {
  type?: string;
  title?: string;
  description?: string;
  default?: unknown;
  minimum?: number;
  maximum?: number;
  enum?: unknown[];
  // profile curve (see generators/vase)
  items?: { prefixItems?: SchemaProperty[]; $ref?: string };
  minItems?: number;
  maxItems?: number;
  widget?: string;
  scale_key?: string;
  curve_key?: string; // part styles: the curve whose stretches they belong to
  // show the field only while other fields have one of these values: {"profile": ["custom"]}. A list of such
  // objects shows it when any one of them holds.
  show_when?: Record<string, unknown> | Record<string, unknown>[];
};

export type ParamSchema = {
  title?: string;
  properties?: Record<string, SchemaProperty>;
  $defs?: Record<string, { properties?: Record<string, SchemaProperty> }>;
};

/** Control points of a profile curve: [height as a fraction 0..1, radius in mm] */
export type Points = number[][];
/** The settings of one part: setting name -> value */
export type PartValues = Record<string, number | string | boolean>;
export type PartList = PartValues[];
export type Value = number | string | boolean | Points | PartList;
export type Values = Record<string, Value>;

type ShowWhen = Record<string, string[]>;
type Base = { key: string; label: string; hint: string; showWhen: ShowWhen[] | null };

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
/** A choice among many fixed designs, shown as a browser of pictures (widget "library"; the entries come from the generator's library). */
export type LibraryField = Base & { kind: "library"; options: string[]; def: string };
export type ToggleField = Base & { kind: "toggle"; def: boolean };
export type CurveField = Base & {
  kind: "curve";
  def: Points;
  minPoints: number;
  maxPoints: number;
  rMin: number; // radius limits in mm
  rMax: number;
  scaleKey: string | null; // the parameter (height_mm) the 0..1 height is a fraction of, for labels
};
export type PartsField = Base & {
  kind: "parts";
  itemFields: Field[]; // the settings every part has
  def: PartList;
  minParts: number;
  maxParts: number;
  curveKey: string | null; // the curve whose stretches the parts belong to: one part between every two points
};
export type UnsupportedField = Base & { kind: "unsupported" };
export type Field = NumberField | ChoiceField | LibraryField | ToggleField | CurveField | PartsField | UnsupportedField;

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
    if (f.kind === "curve" && Array.isArray(v)) {
      out[f.key] = (v as Points).map(([t, r]) => [t, Math.min(f.rMax, Math.max(f.rMin, r))]);
    }
    if (f.kind === "parts" && Array.isArray(v)) {
      out[f.key] = (v as PartList).map((part) => clampValues(f.itemFields, part) as PartValues);
    }
  }
  return out;
}

/** False while a field is hidden by its `show_when` (for example the curve while the profile is not "custom"). */
export function isVisible(field: Field, values: Values): boolean {
  if (field.showWhen === null) return true;
  // any one of the conditions is enough; inside a condition every setting must match
  return field.showWhen.some((condition) =>
    Object.entries(condition).every(([key, allowed]) => {
      const current = values[key];
      return typeof current !== "string" || allowed.includes(current);
    }),
  );
}

function parseCondition(raw: unknown): ShowWhen | null {
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) return null;
  const out: ShowWhen = {};
  for (const [key, allowed] of Object.entries(raw)) {
    if (!Array.isArray(allowed) || !allowed.every((a) => typeof a === "string")) return null;
    out[key] = allowed as string[];
  }
  return Object.keys(out).length > 0 ? out : null;
}

/** One condition, or a list of them (any may hold). A rule that cannot be read is ignored: the field stays visible. */
function parseShowWhen(raw: unknown): ShowWhen[] | null {
  const conditions = (Array.isArray(raw) ? raw : [raw]).map(parseCondition);
  return conditions.length > 0 && conditions.every((c) => c !== null) ? (conditions as ShowWhen[]) : null;
}

function isPartList(value: unknown): value is PartList {
  return (
    Array.isArray(value) &&
    value.length > 0 &&
    value.every(
      (p) => typeof p === "object" && p !== null && !Array.isArray(p) && Object.values(p).every((v) => ["number", "string", "boolean"].includes(typeof v)),
    )
  );
}

function isPoints(value: unknown): value is Points {
  return Array.isArray(value) && value.every((p) => Array.isArray(p) && p.length === 2 && p.every((n) => typeof n === "number"));
}

/** Numbers, text and switches compare directly; point lists compare by content. */
export function sameValue(a: Value | undefined, b: Value | undefined): boolean {
  if (typeof a === "object" || typeof b === "object") return JSON.stringify(a) === JSON.stringify(b);
  return a === b;
}

export function isInRange(value: number, field: Pick<NumberField, "min" | "max">): boolean {
  return (field.min === null || value >= field.min) && (field.max === null || value <= field.max);
}

export function fieldsFromSchema(schema: ParamSchema): Field[] {
  return buildFields(schema.properties ?? {}, schema.$defs ?? {}, true);
}

function buildFields(
  properties: Record<string, SchemaProperty>,
  defs: NonNullable<ParamSchema["$defs"]>,
  allowParts: boolean,
): Field[] {
  return Object.entries(properties).map(([key, prop]): Field => {
    const { label, unit } = labelFor(key);
    const hint = prop.description ?? "";
    const base = { key, label, hint, showWhen: parseShowWhen(prop.show_when) };

    if (Array.isArray(prop.enum) && prop.enum.every((o) => typeof o === "string")) {
      const options = prop.enum as string[];
      if (prop.widget === "library") {
        return { ...base, kind: "library", options, def: typeof prop.default === "string" && options.includes(prop.default) ? prop.default : options[0] };
      }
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
    if (prop.type === "array" && prop.widget === "profile_curve") {
      const [height, radius] = prop.items?.prefixItems ?? [];
      if (isPoints(prop.default) && typeof radius?.minimum === "number" && typeof radius?.maximum === "number" && height) {
        return {
          ...base,
          kind: "curve",
          def: prop.default,
          minPoints: prop.minItems ?? 2,
          maxPoints: prop.maxItems ?? 8,
          rMin: radius.minimum,
          rMax: radius.maximum,
          scaleKey: typeof prop.scale_key === "string" ? prop.scale_key : null,
        };
      }
    }
    if (allowParts && prop.type === "array" && prop.widget === "part_styles" && isPartList(prop.default)) {
      const item = defs[(prop.items?.$ref ?? "").split("/").pop() ?? ""];
      const itemFields = item?.properties ? buildFields(item.properties, defs, false) : [];
      if (itemFields.length > 0 && itemFields.every((f) => f.kind !== "unsupported")) {
        return {
          ...base,
          kind: "parts",
          itemFields,
          def: prop.default,
          minParts: prop.minItems ?? 1,
          maxParts: prop.maxItems ?? 8,
          curveKey: typeof prop.curve_key === "string" ? prop.curve_key : null,
        };
      }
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
  return fields.every((f) => f.kind === "unsupported" || sameValue(values[f.key], f.def));
}
