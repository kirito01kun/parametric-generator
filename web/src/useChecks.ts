import { useEffect, useRef, useState } from "react";
import { fetchCheck, RefusedError } from "./api";
import type { Report } from "./report";
import type { Values } from "./schema";

export type ChecksState =
  | { status: "idle"; report: null }
  | { status: "loading"; report: Report | null }
  | { status: "ready"; report: Report }
  | { status: "error"; message: string; report: Report | null };

const IDLE: ChecksState = { status: "idle", report: null };
const WAIT_MS = 700; // the check takes about a second, so wait until the settings stop changing

/** Runs the quick printability check whenever the settings change. Keeps the last report while the next one is made. */
export function useChecks(generatorId: string | null, values: Values, enabled: boolean): ChecksState {
  const [state, setState] = useState<ChecksState>(IDLE);
  const lastReport = useRef<Report | null>(null);
  const key = JSON.stringify(values);

  useEffect(() => {
    lastReport.current = null;
    setState(IDLE);
  }, [generatorId]);

  useEffect(() => {
    if (generatorId === null || !enabled) return;
    const controller = new AbortController();
    setState({ status: "loading", report: lastReport.current });
    const timer = setTimeout(() => {
      fetchCheck(generatorId, JSON.parse(key) as Values, controller.signal)
        .then((report) => {
          lastReport.current = report;
          setState({ status: "ready", report });
        })
        .catch((err: unknown) => {
          if (controller.signal.aborted) return;
          const message =
            err instanceof RefusedError ? err.message : "The checks could not run. Check that the API is running.";
          setState({ status: "error", message, report: lastReport.current });
        });
    }, WAIT_MS);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [generatorId, key, enabled]);

  return state;
}
