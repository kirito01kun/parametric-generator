import { describe, expect, it } from "vitest";
import { commit, initHistory, MAX_STEPS, MERGE_WINDOW_MS, redo, replace, undo } from "./history";

const v = (n: number) => ({ a: n });

describe("history", () => {
  it("undoes and redoes steps in order", () => {
    let h = initHistory(v(0));
    h = commit(h, v(1), 0);
    h = commit(h, v(2), 10_000);
    h = undo(h);
    expect(h.present).toEqual(v(1));
    h = undo(h);
    expect(h.present).toEqual(v(0));
    expect(undo(h)).toBe(h);
    h = redo(h);
    h = redo(h);
    expect(h.present).toEqual(v(2));
    expect(redo(h)).toBe(h);
  });

  it("merges quick changes to the same setting into one step", () => {
    let h = initHistory(v(0));
    h = commit(h, v(1), 1000, "a");
    h = commit(h, v(2), 1100, "a");
    h = commit(h, v(3), 1200, "a");
    expect(h.past).toHaveLength(1);
    expect(undo(h).present).toEqual(v(0));
  });

  it("does not merge other settings or slow changes", () => {
    let h = initHistory({ a: 0, b: 0 });
    h = commit(h, { a: 1, b: 0 }, 1000, "a");
    h = commit(h, { a: 1, b: 1 }, 1100, "b");
    h = commit(h, { a: 2, b: 1 }, 1200, "a");
    h = commit(h, { a: 3, b: 1 }, 1200 + MERGE_WINDOW_MS, "a");
    expect(h.past).toHaveLength(4);
  });

  it("clears redo steps on a new change and ignores no-op changes", () => {
    let h = commit(initHistory(v(0)), v(1), 0);
    h = undo(h);
    expect(h.future).toHaveLength(1);
    expect(commit(h, v(0), 5)).toBe(h);
    h = commit(h, v(5), 10_000);
    expect(h.future).toHaveLength(0);
  });

  it("does not merge a change right after undo", () => {
    let h = initHistory(v(0));
    h = commit(h, v(1), 1000, "a");
    h = undo(h);
    h = commit(h, v(2), 1050, "a");
    expect(h.past).toHaveLength(1);
    expect(undo(h).present).toEqual(v(0));
  });

  it("replace changes the values without a step", () => {
    let h = commit(initHistory(v(0)), v(1), 0);
    h = replace(h, v(9));
    expect(h.past).toHaveLength(1);
    expect(h.present).toEqual(v(9));
  });

  it("keeps at most MAX_STEPS steps", () => {
    let h = initHistory(v(0));
    for (let i = 1; i <= MAX_STEPS + 20; i++) h = commit(h, v(i), i * 10_000);
    expect(h.past).toHaveLength(MAX_STEPS);
  });
});
