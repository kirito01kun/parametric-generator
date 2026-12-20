import { useCallback, useEffect, useState } from "react";
import { createDesign, deleteDesign, DesignRequestError, fetchDesigns, updateDesign } from "./api";
import type { Design } from "./designs";
import type { Values } from "./schema";

export type DesignsState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "error" }
  | { status: "ready"; designs: Design[] };

export type Notice = { kind: "ok" | "error"; text: string };

export type Designs = {
  state: DesignsState;
  notice: Notice | null;
  busy: boolean;
  retry: () => void;
  /** Each action resolves true when it worked, so the form can clear itself. */
  save: (name: string, values: Values) => Promise<boolean>;
  replace: (id: string, values: Values) => Promise<boolean>;
  rename: (id: string, name: string) => Promise<boolean>;
  remove: (id: string) => Promise<boolean>;
};

const byName = (a: Design, b: Design) => a.name.localeCompare(b.name, "en", { sensitivity: "base" });
const reason = (err: unknown) => (err instanceof DesignRequestError ? err.message : "The API did not answer. Check that it is running.");

/** Loads and changes the saved designs of the selected generator. */
export function useDesigns(generatorId: string | null): Designs {
  const [state, setState] = useState<DesignsState>({ status: "idle" });
  const [notice, setNotice] = useState<Notice | null>(null);
  const [busy, setBusy] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    setNotice(null);
    if (generatorId === null) {
      setState({ status: "idle" });
      return;
    }
    let cancelled = false;
    setState({ status: "loading" });
    fetchDesigns(generatorId)
      .then((designs) => !cancelled && setState({ status: "ready", designs }))
      .catch(() => !cancelled && setState({ status: "error" }));
    return () => {
      cancelled = true;
    };
  }, [generatorId, attempt]);

  const change = useCallback(
    async (job: () => Promise<Design | null>, done: string, edit: (list: Design[], result: Design | null) => Design[]) => {
      setBusy(true);
      try {
        const result = await job();
        setState((s) => (s.status === "ready" ? { status: "ready", designs: edit(s.designs, result).sort(byName) } : s));
        setNotice({ kind: "ok", text: done });
        return true;
      } catch (err) {
        setNotice({ kind: "error", text: reason(err) });
        return false;
      } finally {
        setBusy(false);
      }
    },
    [],
  );

  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  const id = generatorId;
  return {
    state,
    notice,
    busy,
    retry,
    save: (name, values) =>
      id === null
        ? Promise.resolve(false)
        : change(() => createDesign(id, name, values), `Saved “${name}”.`, (list, d) => (d ? [...list, d] : list)),
    replace: (designId, values) =>
      id === null
        ? Promise.resolve(false)
        : change(() => updateDesign(id, designId, { values }), "Updated with the current settings.", (list, d) =>
            d ? list.map((x) => (x.id === designId ? d : x)) : list,
          ),
    rename: (designId, name) =>
      id === null
        ? Promise.resolve(false)
        : change(() => updateDesign(id, designId, { name }), `Renamed to “${name}”.`, (list, d) =>
            d ? list.map((x) => (x.id === designId ? d : x)) : list,
          ),
    remove: (designId) =>
      id === null
        ? Promise.resolve(false)
        : change(
            async () => {
              await deleteDesign(id, designId);
              return null;
            },
            "Deleted.",
            (list) => list.filter((x) => x.id !== designId),
          ),
  };
}
