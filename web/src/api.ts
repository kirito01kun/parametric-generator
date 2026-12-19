export type GeneratorInfo = { id: string; name: string; version: string };

export async function fetchGenerators(): Promise<GeneratorInfo[]> {
  const res = await fetch("/api/generators");
  if (!res.ok) throw new Error(`API answered ${res.status}`);
  return res.json();
}
