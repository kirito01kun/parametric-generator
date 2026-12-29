import { useCallback, useEffect, useState } from "react";
import { fetchLibrary } from "./api";
import type { Library } from "./library";

export type LibraryState = { status: "loading" } | { status: "error" } | { status: "ready"; library: Library };

/** Loads a generator's library once per generator. */
export function useLibrary(generatorId: string): [LibraryState, () => void] {
  const [state, setState] = useState<LibraryState>({ status: "loading" });
  const load = useCallback(() => {
    setState({ status: "loading" });
    fetchLibrary(generatorId)
      .then((library) => setState({ status: "ready", library }))
      .catch(() => setState({ status: "error" }));
  }, [generatorId]);
  useEffect(load, [load]);
  return [state, load];
}
