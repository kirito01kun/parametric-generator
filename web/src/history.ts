import type { Values } from "./schema";

/** Undo/redo state for the settings: the steps before and after the current values. */
export type History = {
  past: Values[];
  present: Values;
  future: Values[];
  /** Key and time of the last change, so a slider drag counts as one step. */
  lastKey: string | null;
  lastAt: number;
};

/** Changes to the same setting closer together than this (ms) are one step. */
export const MERGE_WINDOW_MS = 800;
/** Oldest steps are dropped beyond this. */
export const MAX_STEPS = 100;

export function initHistory(values: Values): History {
  return { past: [], present: values, future: [], lastKey: null, lastAt: 0 };
}

const same = (a: Values, b: Values) => JSON.stringify(a) === JSON.stringify(b);

/**
 * Record a change. With a `key`, quick successive changes to the same setting (dragging a slider,
 * typing a number) merge into one step. A change always clears the redo steps.
 */
export function commit(h: History, next: Values, now: number, key: string | null = null): History {
  if (same(h.present, next)) return h;
  const merge = key !== null && key === h.lastKey && now - h.lastAt < MERGE_WINDOW_MS && h.past.length > 0;
  const past = merge ? h.past : [...h.past, h.present].slice(-MAX_STEPS);
  return { past, present: next, future: [], lastKey: key, lastAt: now };
}

/** Change the current values without adding a step (limits that follow a build volume change). */
export function replace(h: History, next: Values): History {
  return same(h.present, next) ? h : { ...h, present: next };
}

export function undo(h: History): History {
  if (h.past.length === 0) return h;
  const past = h.past.slice(0, -1);
  return { past, present: h.past[h.past.length - 1], future: [h.present, ...h.future], lastKey: null, lastAt: 0 };
}

export function redo(h: History): History {
  if (h.future.length === 0) return h;
  const [present, ...future] = h.future;
  return { past: [...h.past, h.present], present, future, lastKey: null, lastAt: 0 };
}
