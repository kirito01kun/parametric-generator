import { useCallback, useEffect, useState } from "react";
import { fetchSchema } from "./api";
import { defaultValues, fieldsFromSchema, isDefault, type Field, type Value, type Values } from "./schema";

export type ParametersState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "error" }
  | { status: "ready"; fields: Field[] };

export type Parameters = {
  state: ParametersState;
  values: Values;
  setValue: (key: string, value: Value) => void;
  reset: () => void;
  atDefaults: boolean;
  retry: () => void;
};

/** Loads the parameter schema of the selected generator and keeps the current values. */
export function useParameters(generatorId: string | null): Parameters {
  const [state, setState] = useState<ParametersState>({ status: "idle" });
  const [values, setValues] = useState<Values>({});
  const [attempt, setAttempt] = useState(0);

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
        setValues(defaultValues(fields));
        setState({ status: "ready", fields });
      })
      .catch(() => {
        if (!cancelled) setState({ status: "error" });
      });
    return () => {
      cancelled = true;
    };
  }, [generatorId, attempt]);

  const setValue = useCallback((key: string, value: Value) => {
    setValues((prev) => ({ ...prev, [key]: value }));
  }, []);

  const reset = useCallback(() => {
    if (state.status === "ready") setValues(defaultValues(state.fields));
  }, [state]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);

  const atDefaults = state.status === "ready" ? isDefault(state.fields, values) : true;
  return { state, values, setValue, reset, atDefaults, retry };
}
