import type { CloneSiteProgress } from "~/lib/types";

export function formatDuration(ms: number): string {
  if (!Number.isFinite(ms) || ms < 0) return "-";
  const totalSeconds = Math.floor(ms / 1000);
  if (totalSeconds < 60) return `${totalSeconds}s`;

  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  if (minutes < 60) return seconds > 0 ? `${minutes}m ${seconds}s` : `${minutes}m`;

  const hours = Math.floor(minutes / 60);
  const remMinutes = minutes % 60;
  if (remMinutes > 0) return `${hours}h ${remMinutes}m`;
  return `${hours}h`;
}

export function siteElapsedMs(site: CloneSiteProgress, now = Date.now()): number | null {
  if (site.durationMs != null) return site.durationMs;
  if (site.status === "running" && site.startedAt) return now - site.startedAt;
  return null;
}

export function siteElapsedLabel(site: CloneSiteProgress, now = Date.now()): string {
  const elapsed = siteElapsedMs(site, now);
  if (elapsed == null) {
    if (site.status === "waiting") return "-";
    return "…";
  }
  return formatDuration(elapsed);
}

export function batchElapsedMs(
  startedAt: number | null,
  completedAt: number | null,
  now = Date.now(),
): number | null {
  if (startedAt == null) return null;
  return (completedAt ?? now) - startedAt;
}
