import { useCallback, useEffect, useRef, useState } from "react";
import { fetchSchema } from "./api";
import { commit, initHistory, redo as redoH, replace, undo as undoH, type History } from "./history";
import { valuesAfterChange } from "./parts";
import { clampValues, defaultValues, fieldsFromSchema, isDefault, type Field, type Value, type Values } from "./schema";

export type ParametersState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "error" }
  | { status: "ready"; fields: Field[] };

export type Parameters = {
  state: ParametersState;
  values: Values;
  setValue: (key: string, value: Value) => void;
  /** Replace all values at once (picking a preset). */
  apply: (values: Values) => void;
  reset: () => void;
  /** Step back / forward through the changes made to the settings. */
  undo: () => void;
  redo: () => void;
  canUndo: boolean;
  canRedo: boolean;
  atDefaults: boolean;
  retry: () => void;
};

/** Loads the parameter schema of the selected generator and keeps the current values. */
export function useParameters(generatorId: string | null): Parameters {
  const [state, setState] = useState<ParametersState>({ status: "idle" });
  const [history, setHistory] = useState<History>(() => initHistory({}));
  const values = history.present;
  // A fresh start (another generator, a reload): no steps to go back to.
  const setValues = useCallback((v: Values) => setHistory(initHistory(v)), []);
  const [attempt, setAttempt] = useState(0);
  // The build volume the current fields (their maximums) were made for.
  const builtFor = useRef<string | null>(null);
  const volume = typeof values.build_volume === "string" ? values.build_volume : null;

  useEffect(() => {
    if (generatorId === null) {
      setState({ status: "idle" });
      setValues({});
      return;
    }
    let cancelled = false;
    setState({ status: "loading" });
    setValues({});
    fetchSchema(generatorId)
      .then((schema) => {
        if (cancelled) return;
        const fields = fieldsFromSchema(schema);
        const defaults = defaultValues(fields);
        builtFor.current = typeof defaults.build_volume === "string" ? defaults.build_volume : null;
        setValues(defaults);
        setState({ status: "ready", fields });
      })
      .catch(() => {
        if (!cancelled) setState({ status: "error" });
      });
    return () => {
      cancelled = true;
    };
  }, [generatorId, attempt]);

  // Picking another build volume changes the size limits: load them and pull values back inside.
  useEffect(() => {
    if (generatorId === null || state.status !== "ready" || volume === null || volume === builtFor.current) return;
    let cancelled = false;
    fetchSchema(generatorId, volume)
      .then((schema) => {
        if (cancelled) return;
        const fields = fieldsFromSchema(schema);
        builtFor.current = volume;
        setHistory((h) => replace(h, clampValues(fields, h.present)));
        setState({ status: "ready", fields });
      })
      .catch(() => {
        // keep the old limits; the API still refuses a size that does not fit
      });
    return () => {
      cancelled = true;
    };
  }, [generatorId, state.status, volume]);

  // The form's fields, for setValue: changing a curve must also change the parts that belong to it.
  const fieldsNow = useRef<Field[]>([]);
  fieldsNow.current = state.status === "ready" ? state.fields : [];

  const setValue = useCallback((key: string, value: Value) => {
    const now = Date.now();
    setHistory((h) => commit(h, valuesAfterChange(fieldsNow.current, h.present, key, value), now, key));
  }, []);

  // Picking a preset or a design, or resetting, is one step of its own.
  const apply = useCallback((next: Values) => {
    const now = Date.now();
    setHistory((h) => commit(h, next, now));
  }, []);

  const reset = useCallback(() => {
    if (state.status !== "ready") return;
    const next = defaultValues(state.fields);
    const now = Date.now();
    setHistory((h) => commit(h, next, now));
  }, [state]);

  const undo = useCallback(() => setHistory(undoH), []);
  const redo = useCallback(() => setHistory(redoH), []);

  // Ctrl/Cmd+Z, Ctrl/Cmd+Shift+Z and Ctrl+Y. Text fields keep their own undo.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (!(e.ctrlKey || e.metaKey) || e.altKey) return;
      const el = e.target as HTMLElement | null;
      if (el && (el.isContentEditable || el.tagName === "TEXTAREA" || (el.tagName === "INPUT" && !["range", "checkbox", "radio"].includes((el as HTMLInputElement).type)))) return;
      const k = e.key.toLowerCase();
      if (k === "z" && !e.shiftKey) undo();
      else if ((k === "z" && e.shiftKey) || k === "y") redo();
      else return;
      e.preventDefault();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [undo, redo]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);

  const atDefaults = state.status === "ready" ? isDefault(state.fields, values) : true;
  return {
    state,
    values,
    setValue,
    apply,
    reset,
    undo,
    redo,
    canUndo: history.past.length > 0,
    canRedo: history.future.length > 0,
    atDefaults,
    retry,
  };
}
