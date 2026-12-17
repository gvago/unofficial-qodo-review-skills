import { getJson } from "./http.js";

const BASE = process.env.TOGGLES_URL ?? "http://toggles.internal";

/** One HTTP round-trip to the feature-toggle service per call. */
export async function isEnabled(flag: string, companyId: string): Promise<boolean> {
  const body = await getJson<{ enabled: boolean }>("toggles", `${BASE}/flags/${flag}?company=${companyId}`);
  return body.enabled;
}

/** Fetch several flags for one company in a single round-trip. */
export async function getFlags(flags: string[], companyId: string): Promise<Record<string, boolean>> {
  return getJson("toggles", `${BASE}/flags?names=${flags.join(",")}&company=${companyId}`);
}
