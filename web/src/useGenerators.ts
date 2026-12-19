import { useCallback, useEffect, useState } from "react";
import { fetchGenerators, type GeneratorInfo } from "./api";

export type LoadState =
  | { status: "loading" }
  | { status: "error" }
  | { status: "ready"; generators: GeneratorInfo[] };

export function useGenerators(): [LoadState, () => void] {
  const [state, setState] = useState<LoadState>({ status: "loading" });

  const load = useCallback(() => {
    setState({ status: "loading" });
    fetchGenerators()
      .then((generators) => setState({ status: "ready", generators }))
      .catch(() => setState({ status: "error" }));
  }, []);

  useEffect(load, [load]);
  return [state, load];
}
