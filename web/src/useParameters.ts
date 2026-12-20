import { useCallback, useEffect, useRef, useState } from "react";
import { fetchSchema } from "./api";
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
  atDefaults: boolean;
  retry: () => void;
};

/** Loads the parameter schema of the selected generator and keeps the current values. */
export function useParameters(generatorId: string | null): Parameters {
  const [state, setState] = useState<ParametersState>({ status: "idle" });
  const [values, setValues] = useState<Values>({});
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
        setValues((prev) => clampValues(fields, prev));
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
    setValues((prev) => valuesAfterChange(fieldsNow.current, prev, key, value));
  }, []);

  const apply = useCallback((next: Values) => setValues(next), []);

  const reset = useCallback(() => {
    if (state.status === "ready") setValues(defaultValues(state.fields));
  }, [state]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);

  const atDefaults = state.status === "ready" ? isDefault(state.fields, values) : true;
  return { state, values, setValue, apply, reset, atDefaults, retry };
}
