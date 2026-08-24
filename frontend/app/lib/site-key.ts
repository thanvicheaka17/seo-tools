/** Match backend ``site_key()`` / clone grouping. */
import type { SiteUrlGroup } from "./types";

export type { SiteUrlGroup } from "./types";

export function normalizeSiteKey(hostname: string): string {
  let value = hostname.trim().toLowerCase();
  if (!value) return "";

  let host = value;
  let port: string | null = null;
  const colon = value.indexOf(":");
  if (colon > -1) {
    host = value.slice(0, colon);
    port = value.slice(colon + 1);
  }
  if (host.startsWith("www.")) host = host.slice(4);
  return port ? `${host}:${port}` : host;
}

export function siteKeyFromUrl(raw: string): string | null {
  try {
    const normalized =
      raw.startsWith("http://") || raw.startsWith("https://") ? raw : `https://${raw}`;
    const parsed = new URL(normalized);
    let host = parsed.hostname.toLowerCase();
    if (host.startsWith("www.")) host = host.slice(4);
    const port = parsed.port || null;
    const key = port ? `${host}:${port}` : host;
    return key || null;
  } catch {
    return null;
  }
}

export function siteKeysFromUrls(urls: string[]): string[] {
  const keys = new Set<string>();
  for (const raw of urls) {
    const key = siteKeyFromUrl(raw);
    if (key) keys.add(key);
  }
  return [...keys];
}

export function siteKeysMatch(a: string, b: string): boolean {
  return normalizeSiteKey(a) === normalizeSiteKey(b);
}

/** Group input URLs by site key (same rules as the clone API). */
export function groupUrlsBySite(rawUrls: string[]): SiteUrlGroup[] {
  const groups = new Map<string, string[]>();

  for (const raw of rawUrls) {
    const key = siteKeyFromUrl(raw);
    if (!key) continue;
    const list = groups.get(key) ?? [];
    if (!list.includes(raw)) list.push(raw);
    groups.set(key, list);
  }

  return [...groups.entries()].map(([hostname, urls]) => ({ hostname, urls }));
}
