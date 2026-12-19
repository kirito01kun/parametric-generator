import { useCallback, useEffect, useState } from "react";
import { downloadExport, RefusedError, type ExportKind } from "./api";
import type { Values } from "./schema";

export type ExportNotice = { kind: "ok" | "error"; text: string } | null;

export type Exporter = {
  busy: ExportKind | null;
  notice: ExportNotice;
  run: (kind: ExportKind) => void;
};

/** Downloads the STL or the views image for the current settings and tells the person how it went. */
export function useExport(generatorId: string | null, values: Values): Exporter {
  const [busy, setBusy] = useState<ExportKind | null>(null);
  const [notice, setNotice] = useState<ExportNotice>(null);
  const key = JSON.stringify(values);

  // A message about earlier settings should not stay once the settings change.
  useEffect(() => setNotice(null), [generatorId, key]);

  const run = useCallback(
    (kind: ExportKind) => {
      if (generatorId === null || busy !== null) return;
      setBusy(kind);
      setNotice(null);
      downloadExport(generatorId, kind, JSON.parse(key) as Values)
        .then((name) => setNotice({ kind: "ok", text: `Saved ${name}` }))
        .catch((err: unknown) =>
          setNotice({
            kind: "error",
            text: err instanceof RefusedError ? err.message : "The download failed. Check that the API is running.",
          }),
        )
        .finally(() => setBusy(null));
    },
    [generatorId, key, busy],
  );

  return { busy, notice, run };
}
