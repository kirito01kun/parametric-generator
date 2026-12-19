import { parsePrintBox } from "./bed";
import { decodeMesh, type Mesh } from "./mesh";
import type { ParamSchema, Values } from "./schema";

export type GeneratorInfo = { id: string; name: string; version: string };

export async function fetchGenerators(): Promise<GeneratorInfo[]> {
  const res = await fetch("/api/generators");
  if (!res.ok) throw new Error(`API answered ${res.status}`);
  return res.json();
}

/** Pass a build volume ("tall", "wide") to get the size limits for that print box variant. */
export async function fetchSchema(generatorId: string, buildVolume?: string): Promise<ParamSchema> {
  const query = buildVolume ? `?build_volume=${encodeURIComponent(buildVolume)}` : "";
  const res = await fetch(`/api/generators/${encodeURIComponent(generatorId)}/schema${query}`);
  if (!res.ok) throw new Error(`API answered ${res.status}`);
  return res.json();
}

/** The API refused the settings (422); the message is written for the person using the form. */
export class PreviewError extends Error {}

/** Builds a low-resolution mesh for the given settings. Pass a signal to cancel a stale request. */
export async function fetchPreview(generatorId: string, values: Values, signal: AbortSignal): Promise<Mesh> {
  const res = await fetch(`/api/generators/${encodeURIComponent(generatorId)}/preview`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(values),
    signal,
  });
  if (res.status === 422) {
    const body = await res.json().catch(() => null);
    throw new PreviewError(typeof body?.detail === "string" ? body.detail : "These settings cannot be built.");
  }
  if (!res.ok) throw new Error(`API answered ${res.status}`);
  return decodeMesh(await res.arrayBuffer(), parsePrintBox(res.headers.get("X-Print-Box-Mm")));
}
