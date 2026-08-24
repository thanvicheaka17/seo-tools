import type { CloneSiteProgress } from "./types";

/** Mirror backend crawl stats into a visible percent value. */
export function deriveClonePercent(
  pagesVisited: number,
  filesDownloaded: number,
  maxPages = 50,
): number {
  if (pagesVisited === 0 && filesDownloaded === 0) return 0;

  const cap = Math.max(maxPages, 1);
  const pagePart = (pagesVisited / cap) * 55;
  const filePart = Math.min(35, filesDownloaded * 0.55);
  return Math.min(99, Math.round(8 + pagePart + filePart));
}

/** Best percent to show: stream value merged with live pages/files stats. */
export function displayClonePercent(site: CloneSiteProgress): number {
  if (site.status === "waiting") return 0;
  if (site.status === "complete") return site.percent ?? 100;
  if (site.status === "error") return 0;

  const hasWork = site.pagesVisited > 0 || site.filesDownloaded > 0;
  const stream = site.percent ?? 0;
  const derived = hasWork
    ? deriveClonePercent(site.pagesVisited, site.filesDownloaded, site.maxPages ?? 50)
    : 0;

  if (!hasWork && stream <= 0) return 0;
  return Math.max(stream, derived);
}
