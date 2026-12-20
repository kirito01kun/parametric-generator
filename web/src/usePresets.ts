import { useCallback, useEffect, useState } from "react";
import { fetchPresets } from "./api";
import type { Presets } from "./presets";

export type PresetsState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "error" }
  | { status: "ready"; presets: Presets };

/** Loads the named presets of the selected generator. */
export function usePresets(generatorId: string | null): [PresetsState, () => void] {
  const [state, setState] = useState<PresetsState>({ status: "idle" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (generatorId === null) {
      setState({ status: "idle" });
      return;
    }
    let cancelled = false;
    setState({ status: "loading" });
    fetchPresets(generatorId)
      .then((presets) => !cancelled && setState({ status: "ready", presets }))
      .catch(() => !cancelled && setState({ status: "error" }));
    return () => {
      cancelled = true;
    };
  }, [generatorId, attempt]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  return [state, retry];
}
