// Parts: with a profile curve, each stretch between two neighbouring points can have settings of its own.
// The list of parts follows the points: adding a point splits a part in two, removing one merges two.
// Pure functions, no React: easy to test.
import type { Field, PartList, PartsField, PartValues, Points, Value, Values } from "./schema";

/** Index of the first point whose height differs: where a point was inserted (new list) or removed (old list). */
function firstDifference(a: Points, b: Points): number {
  const n = Math.min(a.length, b.length);
  for (let i = 0; i < n; i++) if (a[i][0] !== b[i][0]) return i;
  return n;
}

/**
 * The parts after the curve changed from `before` to `after`.
 * A point added inside part k splits it: both halves keep its settings. A point removed merges its two
 * parts: the lower one's settings stay. Dragging a point (same count) changes nothing.
 */
export function syncParts(before: Points, after: Points, parts: PartList): PartList {
  if (after.length === before.length + 1) {
    const at = Math.max(1, firstDifference(before, after)); // the new point; the part it splits is at - 1
    const split = Math.min(at - 1, parts.length - 1);
    return [...parts.slice(0, split + 1), parts[split], ...parts.slice(split + 1)];
  }
  if (after.length === before.length - 1) {
    const gone = Math.max(1, firstDifference(before, after)); // the removed point: parts gone - 1 and gone merge
    return [...parts.slice(0, gone), ...parts.slice(gone + 1)];
  }
  return parts;
}

/** Exactly `count` parts: extra ones are cut off, missing ones are copies of `filler`. */
export function normalizeParts(parts: PartList, count: number, filler: PartValues): PartList {
  if (parts.length === count) return parts;
  return Array.from({ length: count }, (_, i) => parts[i] ?? filler);
}

/** The settings of a new part: every setting at its default. */
export function defaultPart(field: PartsField): PartValues {
  const part: PartValues = {};
  for (const f of field.itemFields) if (f.kind !== "unsupported" && f.kind !== "curve" && f.kind !== "parts") part[f.key] = f.def;
  return part;
}

/** The parts field that belongs to curve `key`, if the form has one. */
function partsFor(fields: Field[], key: string): PartsField | undefined {
  return fields.find((f): f is PartsField => f.kind === "parts" && f.curveKey === key);
}

/** New values after `key` was set to `value`; when it is a curve, the parts that belong to it follow its points. */
export function valuesAfterChange(fields: Field[], values: Values, key: string, value: Value): Values {
  const next: Values = { ...values, [key]: value };
  const parts = partsFor(fields, key);
  const before = values[key];
  if (parts && Array.isArray(before) && Array.isArray(value) && Array.isArray(values[parts.key])) {
    next[parts.key] = syncParts(before as Points, value as Points, values[parts.key] as PartList);
  }
  return next;
}

/** Make every list of parts as long as its curve has parts (points - 1), for values that were set all at once (a preset). */
export function normalizeLinkedParts(fields: Field[], values: Values): Values {
  const next: Values = { ...values };
  for (const f of fields) {
    if (f.kind !== "parts" || f.curveKey === null) continue;
    const points = values[f.curveKey];
    const parts = values[f.key];
    if (Array.isArray(points) && Array.isArray(parts)) {
      const list = parts as PartList;
      next[f.key] = normalizeParts(list, Math.max(points.length - 1, 1), list[list.length - 1] ?? defaultPart(f));
    }
  }
  return next;
}
