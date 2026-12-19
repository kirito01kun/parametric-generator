import { useEffect, useRef, useState } from "react";
import { fetchPreview, PreviewError } from "./api";
import type { Mesh } from "./mesh";
import type { Values } from "./schema";

export type PreviewState =
  | { status: "idle"; mesh: null }
  | { status: "loading"; mesh: Mesh | null }
  | { status: "ready"; mesh: Mesh }
  | { status: "error"; message: string; mesh: Mesh | null };

const IDLE: PreviewState = { status: "idle", mesh: null };
const WAIT_MS = 250; // after the last change, so dragging a slider does not flood the API

/**
 * Asks the API for a preview mesh whenever the settings change. Keeps the last good mesh on screen
 * while the next one is built, and drops it when another generator is picked.
 */
export function usePreview(generatorId: string | null, values: Values, enabled: boolean): PreviewState {
  const [state, setState] = useState<PreviewState>(IDLE);
  const lastMesh = useRef<Mesh | null>(null);
  const key = JSON.stringify(values);

  useEffect(() => {
    lastMesh.current = null;
    setState(IDLE);
  }, [generatorId]);

  useEffect(() => {
    if (generatorId === null || !enabled) return;
    const controller = new AbortController();
    setState({ status: "loading", mesh: lastMesh.current });
    const timer = setTimeout(() => {
      fetchPreview(generatorId, JSON.parse(key) as Values, controller.signal)
        .then((mesh) => {
          lastMesh.current = mesh;
          setState({ status: "ready", mesh });
        })
        .catch((err: unknown) => {
          if (controller.signal.aborted) return;
          const message =
            err instanceof PreviewError ? err.message : "The preview could not be built. Check that the API is running.";
          setState({ status: "error", message, mesh: lastMesh.current });
        });
    }, WAIT_MS);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [generatorId, key, enabled]);

  return state;
}
