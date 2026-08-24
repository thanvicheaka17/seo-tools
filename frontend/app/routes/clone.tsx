import { useCallback, useRef, useState } from "react";
import { flushSync } from "react-dom";
import type { Route } from "./+types/clone";
import { deriveClonePercent } from "~/lib/clone-progress";
import { cloneWebsitesBatchStream } from "~/lib/api";
import type { CloneView, CloneFormValues, CloneSiteProgress, CloneStreamEvent } from "~/lib/types";
import { groupUrlsBySite, normalizeSiteKey, siteKeysMatch } from "~/lib/site-key";
import { ProtectedRoute } from "~/components/protected-route";
import { ToolAccessRoute } from "~/components/subscription/tool-access-route";
import { CloneForm } from "~/components/clone/form";
import { CloneBatchView } from "~/components/clone/batch-view";
import { useToast } from "~/components/toast";
import { AppShell } from "~/components/app-shell";
import { PageHeader } from "~/components/ui/page-header";

export function meta({}: Route.MetaArgs) {
  return [
    { title: "Website Clone - SEO Toolkit" },
    { name: "description", content: "Mirror websites into static offline copies" },
  ];
}

function normalizeCloneUrl(raw: string): string {
  const trimmed = raw.trim();
  if (trimmed.startsWith("http://") || trimmed.startsWith("https://")) return trimmed;
  return `https://${trimmed}`;
}

function initialSites(hostnames: string[]): CloneSiteProgress[] {
  return hostnames.map((hostname) => ({
    hostname: normalizeSiteKey(hostname) || hostname,
    status: "waiting",
    pagesVisited: 0,
    filesDownloaded: 0,
    maxPages: 50,
  }));
}

function findSiteIndex(sites: CloneSiteProgress[], hostname: string): number {
  return sites.findIndex((site) => siteKeysMatch(site.hostname, hostname));
}

function isTerminal(site: CloneSiteProgress): boolean {
  return site.status === "complete" || site.status === "error";
}

function siteFromResult(
  result: {
    hostname: string;
    pagesVisited: number;
    filesDownloaded: number;
    percent?: number;
    downloadable?: boolean;
    error?: string;
    truncated?: boolean;
    maxPages?: number;
    elapsedSeconds?: number;
  },
  timing?: Pick<CloneSiteProgress, "startedAt">,
): CloneSiteProgress {
  const noFiles = result.filesDownloaded === 0;
  const failed = Boolean(result.error) || noFiles;
  const completedAt = Date.now();
  const durationMs =
    result.elapsedSeconds != null
      ? Math.round(result.elapsedSeconds * 1000)
      : timing?.startedAt
        ? completedAt - timing.startedAt
        : undefined;

  return {
    hostname: result.hostname,
    status: failed ? "error" : "complete",
    pagesVisited: result.pagesVisited,
    filesDownloaded: result.filesDownloaded,
    percent: failed ? undefined : (result.percent ?? 100),
    downloadable: !failed && (result.downloadable ?? result.filesDownloaded > 0),
    error: result.error ?? (noFiles ? "No files saved - nothing to download" : undefined),
    truncated: result.truncated,
    maxPages: result.maxPages,
    startedAt: timing?.startedAt,
    completedAt,
    durationMs,
  };
}

function upsertSite(sites: CloneSiteProgress[], row: CloneSiteProgress): CloneSiteProgress[] {
  const index = findSiteIndex(sites, row.hostname);
  if (index === -1) return [...sites, row];
  const next = [...sites];
  next[index] = { ...row, hostname: sites[index].hostname };
  return next;
}

function patchSite(
  sites: CloneSiteProgress[],
  hostname: string,
  patch: Partial<CloneSiteProgress>,
): CloneSiteProgress[] {
  const index = findSiteIndex(sites, hostname);
  if (index === -1) {
    const key = normalizeSiteKey(hostname) || hostname;
    return [
      ...sites,
      {
        hostname: key,
        status: "waiting",
        pagesVisited: 0,
        filesDownloaded: 0,
        maxPages: 50,
        ...patch,
      },
    ];
  }

  const site = sites[index];
  if (isTerminal(site)) return sites;

  const next = [...sites];
  next[index] = { ...site, ...patch, hostname: site.hostname };
  return next;
}

function applyStreamEvent(
  sites: CloneSiteProgress[],
  event: CloneStreamEvent,
): CloneSiteProgress[] {
  switch (event.type) {
    case "batch_start": {
      let next = [...sites];
      for (const hostname of event.hostnames) {
        const index = findSiteIndex(next, hostname);
        if (index === -1) {
          next.push({
            hostname: normalizeSiteKey(hostname) || hostname,
            status: "waiting",
            pagesVisited: 0,
            filesDownloaded: 0,
            maxPages: 50,
          });
        }
      }
      return next;
    }
    case "site_start": {
      const index = findSiteIndex(sites, event.hostname);
      const existing = index !== -1 ? sites[index] : null;
      const streamPct = Number(event.percent) || 0;
      return patchSite(sites, event.hostname, {
        status: "running",
        percent: Math.max(streamPct, existing?.percent ?? 0),
        startedAt: existing?.startedAt ?? Date.now(),
      });
    }
    case "site_progress": {
      const index = findSiteIndex(sites, event.hostname);
      if (index !== -1 && isTerminal(sites[index])) return sites;

      const existing = index !== -1 ? sites[index] : null;
      const maxPages = existing?.maxPages ?? 50;
      const pages = Number(event.pagesVisited) || 0;
      const files = Number(event.filesDownloaded) || 0;
      const streamPct = Number(event.percent) || 0;
      const derived = deriveClonePercent(pages, files, maxPages);
      const percent = Math.max(streamPct, derived, existing?.percent ?? 0);

      return patchSite(sites, event.hostname, {
        status: "running",
        pagesVisited: pages,
        filesDownloaded: files,
        percent,
        maxPages,
      });
    }
    case "site_complete": {
      const index = findSiteIndex(sites, event.hostname);
      const existing = index !== -1 ? sites[index] : null;
      return upsertSite(
        sites,
        siteFromResult(
          {
            ...event.result,
            hostname: event.result.hostname || event.hostname,
          },
          { startedAt: existing?.startedAt },
        ),
      );
    }
    case "batch_complete": {
      let next = [...sites];
      for (const result of event.data.results) {
        const index = findSiteIndex(next, result.hostname);
        if (index === -1 || !isTerminal(next[index])) {
          next = upsertSite(
            next,
            siteFromResult(result, { startedAt: next[index]?.startedAt }),
          );
        }
      }
      return next;
    }
    default:
      return sites;
  }
}

export default function ClonePage() {
  const { showToast } = useToast();
  const [view, setView] = useState<CloneView>("form");
  const [sites, setSites] = useState<CloneSiteProgress[]>([]);
  const [batchDone, setBatchDone] = useState(false);
  const [batchStartedAt, setBatchStartedAt] = useState<number | null>(null);
  const [batchCompletedAt, setBatchCompletedAt] = useState<number | null>(null);
  const sitesRef = useRef<CloneSiteProgress[]>([]);

  function flushSites(urgent = false) {
    if (urgent) {
      flushSync(() => setSites([...sitesRef.current]));
      return;
    }
    setSites([...sitesRef.current]);
  }

  function handleReset() {
    setView("form");
    setSites([]);
    setBatchDone(false);
    setBatchStartedAt(null);
    setBatchCompletedAt(null);
    sitesRef.current = [];
  }

  const handleStreamEvent = useCallback((event: CloneStreamEvent) => {
    sitesRef.current = applyStreamEvent(sitesRef.current, event);
    const urgent =
      event.type === "site_complete" ||
      event.type === "site_progress" ||
      event.type === "site_start";
    flushSites(urgent);
  }, []);

  async function handleClone(values: CloneFormValues) {
    const normalizedUrls = values.urls.map(normalizeCloneUrl);
    const groups = groupUrlsBySite(normalizedUrls);
    if (!groups.length) {
      showToast("No valid URLs to clone");
      return;
    }

    const allUrls = groups.flatMap((group) => group.urls.map(normalizeCloneUrl));
    const initial = initialSites(groups.map((group) => group.hostname));
    sitesRef.current = initial;
    setSites(initial);
    setBatchDone(false);
    setBatchStartedAt(Date.now());
    setBatchCompletedAt(null);
    setView("running");

    try {
      await cloneWebsitesBatchStream(
        { urls: allUrls, maxPages: 50 },
        handleStreamEvent,
      );

      const ok = sitesRef.current.filter((s) => s.status === "complete" && !s.error).length;
      const failed = sitesRef.current.filter((s) => s.status === "error").length;

      flushSites(true);
      setBatchCompletedAt(Date.now());
      setBatchDone(true);

      if (failed > 0) {
        showToast(`Finished: ${ok} cloned, ${failed} failed`);
      } else {
        showToast(`Cloned ${ok} site${ok === 1 ? "" : "s"}`);
      }
    } catch (err) {
      flushSites();
      setBatchCompletedAt(Date.now());
      setBatchDone(true);
      showToast(err instanceof Error ? err.message : "Clone failed");
    }
  }

  return (
    <ProtectedRoute>
      <ToolAccessRoute toolId="clone">
        <AppShell title="Website Clone" description="Mirror websites into static offline copies">
          <PageHeader
            title="Website Clone"
            description="Mirror any site into a downloadable ZIP archive."
          />

          <div className="mx-auto space-y-6">
            {view === "form" && <CloneForm onSubmit={handleClone} />}

            {view === "running" && sites.length > 0 && (
              <CloneBatchView
                sites={sites}
                batchDone={batchDone}
                batchStartedAt={batchStartedAt}
                batchCompletedAt={batchCompletedAt}
                onNewClone={handleReset}
              />
            )}
          </div>
        </AppShell>
      </ToolAccessRoute>
    </ProtectedRoute>
  );
}
