import { parsePrintBox } from "./bed";
import { decodeMesh, type Mesh } from "./mesh";
import type { Library } from "./library";
import { filenameFromDisposition, type Report } from "./report";
import { parseDesigns, type Design } from "./designs";
import { parsePresets, type Presets } from "./presets";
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

export async function fetchPresets(generatorId: string): Promise<Presets> {
  const res = await fetch(`/api/generators/${encodeURIComponent(generatorId)}/presets`);
  if (!res.ok) throw new Error(`API answered ${res.status}`);
  return parsePresets(await res.json());
}

/** The gallery picture of a preset (404 until `python cli/main.py gallery <id>` has drawn it). */
export function presetImageUrl(generatorId: string, name: string): string {
  return `/api/generators/${encodeURIComponent(generatorId)}/presets/${encodeURIComponent(name)}/image`;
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

/** The API refused a check or export (422); the message is written for the person using the form. */
export class RefusedError extends Error {}

/** The report of the quick printability check (preview resolution). */
export async function fetchCheck(generatorId: string, values: Values, signal: AbortSignal): Promise<Report> {
  const res = await fetch(`/api/generators/${encodeURIComponent(generatorId)}/check`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(values),
    signal,
  });
  if (res.status === 422) throw new RefusedError(await refusalMessage(res, "These settings cannot be checked."));
  if (!res.ok) throw new Error(`API answered ${res.status}`);
  return res.json();
}

export type ExportKind = "stl" | "collage";

const EXPORT_PATH: Record<ExportKind, string> = { stl: "export/stl", collage: "export/collage" };
const EXPORT_FALLBACK_NAME: Record<ExportKind, string> = { stl: "model.stl", collage: "model-views.png" };

/** Builds the file on the server and saves it through the browser. Returns the file name. */
export async function downloadExport(generatorId: string, kind: ExportKind, values: Values): Promise<string> {
  const res = await fetch(`/api/generators/${encodeURIComponent(generatorId)}/${EXPORT_PATH[kind]}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(values),
  });
  if (res.status === 422) throw new RefusedError(await refusalMessage(res, "These settings cannot be exported."));
  if (!res.ok) throw new Error(`API answered ${res.status}`);
  const name = filenameFromDisposition(res.headers.get("Content-Disposition"), EXPORT_FALLBACK_NAME[kind]);
  const url = URL.createObjectURL(await res.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
  return name;
}

async function refusalMessage(res: Response, fallback: string): Promise<string> {
  const body = await res.json().catch(() => null);
  return typeof body?.detail === "string" ? body.detail : fallback;
}

// Saved designs ------------------------------------------------------------------------------

/** The API refused a design request (422, 404); the message is written for the person. */
export class DesignRequestError extends Error {}

const designsUrl = (generatorId: string, designId?: string) =>
  `/api/generators/${encodeURIComponent(generatorId)}/designs${designId ? `/${encodeURIComponent(designId)}` : ""}`;

async function designFailure(res: Response): Promise<Error> {
  const body = await res.json().catch(() => null);
  if ((res.status === 422 || res.status === 404) && typeof body?.detail === "string") return new DesignRequestError(body.detail);
  return new Error(`API answered ${res.status}`);
}

export async function fetchDesigns(generatorId: string): Promise<Design[]> {
  const res = await fetch(designsUrl(generatorId));
  if (!res.ok) throw await designFailure(res);
  return parseDesigns(await res.json());
}

const json = (body: unknown): RequestInit => ({
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export async function createDesign(generatorId: string, name: string, values: Values): Promise<Design> {
  const res = await fetch(designsUrl(generatorId), { method: "POST", ...json({ name, values }) });
  if (!res.ok) throw await designFailure(res);
  return parseDesigns([await res.json()])[0];
}

/** Rename (`name`) and/or replace the settings (`values`). */
export async function updateDesign(generatorId: string, designId: string, change: { name?: string; values?: Values }): Promise<Design> {
  const res = await fetch(designsUrl(generatorId, designId), { method: "PUT", ...json(change) });
  if (!res.ok) throw await designFailure(res);
  return parseDesigns([await res.json()])[0];
}

export async function deleteDesign(generatorId: string, designId: string): Promise<void> {
  const res = await fetch(designsUrl(generatorId, designId), { method: "DELETE" });
  if (!res.ok) throw await designFailure(res);
}

/** The generator's library of fixed designs (404 for a generator without one). */
export async function fetchLibrary(generatorId: string): Promise<Library> {
  const res = await fetch(`/api/generators/${encodeURIComponent(generatorId)}/library`);
  if (!res.ok) throw new Error(`API answered ${res.status}`);
  return res.json();
}

/** The picture (an SVG) of one library entry. */
export function libraryImageUrl(generatorId: string, entryId: string): string {
  return `/api/generators/${encodeURIComponent(generatorId)}/library/${encodeURIComponent(entryId)}/image`;
}
