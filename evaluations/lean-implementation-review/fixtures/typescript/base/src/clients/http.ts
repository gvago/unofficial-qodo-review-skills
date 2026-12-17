import { UpstreamError } from "../errors.js";

export async function getJson<T>(service: string, url: string): Promise<T> {
  let res: Response;
  try {
    res = await fetch(url, { headers: { accept: "application/json" } });
  } catch {
    throw new UpstreamError(service, 0);
  }
  if (!res.ok) throw new UpstreamError(service, res.status);
  try {
    return (await res.json()) as T;
  } catch {
    throw new UpstreamError(service, res.status);
  }
}
