import { useCallback, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import type { Route } from "./+types/clone";
import { deriveClonePercent } from "~/lib/clone-progress";
import {
  dismissCloneJob,
  getActiveCloneJob,
  startCloneJob,
  streamCloneJob,
} from "~/lib/api";
import type {
  CloneFormValues,
  CloneJobSummary,
  CloneSiteProgress,
  CloneStreamEvent,
  CloneView,
} from "~/lib/types";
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
    finalHostname?: string;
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
  completedAt: number = Date.now(),
): CloneSiteProgress {
  const noFiles = result.filesDownloaded === 0;
  const failed = Boolean(result.error) || noFiles;
  const durationMs =
    result.elapsedSeconds != null
      ? Math.round(result.elapsedSeconds * 1000)
      : timing?.startedAt
        ? completedAt - timing.startedAt
        : undefined;

  return {
    hostname: result.hostname,
    finalHostname: result.finalHostname,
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
  // Keep the original hostname as the stable row id (seed redirect target goes in finalHostname).
  next[index] = {
    ...row,
    hostname: sites[index].hostname,
    finalHostname: row.finalHostname ?? sites[index].finalHostname,
  };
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
  // Replayed events (after a refresh) carry the server time they happened.
  const at = event.ts ?? Date.now();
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
        startedAt: existing?.startedAt ?? at,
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
      // Match by stable event hostname (original seed), not result.finalHostname.
      const index = findSiteIndex(sites, event.hostname);
      const existing = index !== -1 ? sites[index] : null;
      return upsertSite(
        sites,
        siteFromResult(
          {
            ...event.result,
            hostname: event.hostname || event.result.hostname,
            finalHostname: event.result.finalHostname,
          },
          { startedAt: existing?.startedAt },
          at,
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
            siteFromResult(result, { startedAt: next[index]?.startedAt }, at),
          );
        } else if (result.finalHostname && !next[index].finalHostname) {
          const copy = [...next];
          copy[index] = { ...copy[index], finalHostname: result.finalHostname };
          next = copy;
        }
      }
      return next;
    }
    default:
      return sites;
  }
}

const RECONNECT_DELAY_MS = 2000;
const MAX_RECONNECTS = 10;

function errorStatus(err: unknown): number | undefined {
  return typeof err === "object" && err !== null && "status" in err
    ? (err as { status?: number }).status
    : undefined;
}

export default function ClonePage() {
  const { showToast } = useToast();
  const [view, setView] = useState<CloneView>("form");
  const [restoring, setRestoring] = useState(true);
  const [sites, setSites] = useState<CloneSiteProgress[]>([]);
  const [batchDone, setBatchDone] = useState(false);
  const [batchStartedAt, setBatchStartedAt] = useState<number | null>(null);
  const [batchCompletedAt, setBatchCompletedAt] = useState<number | null>(null);
  const sitesRef = useRef<CloneSiteProgress[]>([]);
  const jobIdRef = useRef<string | null>(null);
  const lastEventAtRef = useRef<number | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const isCloning = view === "running" && !batchDone;

  // When returning to this tab, paint any progress that arrived while hidden.
  useEffect(() => {
    if (!isCloning) return;

    const onVisibility = () => {
      if (document.visibilityState === "visible") {
        flushSites(true);
      }
    };
    document.addEventListener("visibilitychange", onVisibility);
    return () => document.removeEventListener("visibilitychange", onVisibility);
  }, [isCloning]);

  // Leaving the page only detaches the viewer; the clone keeps running on the server.
  useEffect(() => () => abortRef.current?.abort(), []);

  function flushSites(urgent = false) {
    if (urgent) {
      flushSync(() => setSites([...sitesRef.current]));
      return;
    }
    setSites([...sitesRef.current]);
  }

  function handleReset() {
    abortRef.current?.abort();
    const jobId = jobIdRef.current;
    jobIdRef.current = null;
    if (jobId) void dismissCloneJob(jobId).catch(() => undefined);
    setView("form");
    setSites([]);
    setBatchDone(false);
    setBatchStartedAt(null);
    setBatchCompletedAt(null);
    sitesRef.current = [];
  }

  const handleStreamEvent = useCallback((event: CloneStreamEvent) => {
    sitesRef.current = applyStreamEvent(sitesRef.current, event);
    if (event.ts) lastEventAtRef.current = event.ts;

    const isTerminal =
      event.type === "site_complete" || event.type === "batch_complete";
    const tabHidden =
      typeof document !== "undefined" && document.visibilityState === "hidden";

    // While the tab is hidden, keep updating the ref but skip expensive paints.
    if (tabHidden && !isTerminal) {
      return;
    }

    const urgent =
      event.type === "site_complete" ||
      event.type === "site_progress" ||
      event.type === "site_start";
    flushSites(urgent);
  }, []);

  function finishBatch(message?: string) {
    flushSites(true);
    setBatchCompletedAt(lastEventAtRef.current ?? Date.now());
    setBatchDone(true);
    if (message) showToast(message);
  }

  /** Show a job and follow its event stream, reconnecting if the connection drops. */
  async function attachToJob(job: CloneJobSummary) {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    jobIdRef.current = job.jobId;
    lastEventAtRef.current = null;

    const initial = initialSites(job.hostnames);
    sitesRef.current = initial;
    setSites(initial);
    setBatchDone(false);
    setBatchStartedAt(job.createdAt);
    setBatchCompletedAt(null);
    setView("running");

    for (let attempt = 0; ; attempt++) {
      // Each connection replays the whole job, so start from a clean slate.
      sitesRef.current = initial;
      try {
        await streamCloneJob(job.jobId, handleStreamEvent, controller.signal);
        if (controller.signal.aborted) return;

        const ok = sitesRef.current.filter((s) => s.status === "complete" && !s.error).length;
        const failed = sitesRef.current.filter((s) => s.status === "error").length;
        // A job that was already finished when we attached is just being shown again.
        finishBatch(
          job.done
            ? undefined
            : failed > 0
              ? `Finished: ${ok} cloned, ${failed} failed`
              : `Cloned ${ok} site${ok === 1 ? "" : "s"}`,
        );
        return;
      } catch (err) {
        if (controller.signal.aborted) return;
        const status = errorStatus(err);
        if (status === 404) {
          finishBatch("Clone job was lost (the server restarted) - start it again");
          return;
        }
        // Clone errors reported by the job itself are final.
        if (status === 500 || status === 401 || status === 403 || attempt >= MAX_RECONNECTS) {
          finishBatch(err instanceof Error ? err.message : "Clone failed");
          return;
        }
        // Network blip: the job keeps running server-side; reconnect and replay.
        await new Promise((resolve) => setTimeout(resolve, RECONNECT_DELAY_MS));
        if (controller.signal.aborted) return;
      }
    }
  }

  // On load (e.g. after a refresh), re-attach to a clone that is still running
  // or finished recently.
  useEffect(() => {
    let cancelled = false;
    getActiveCloneJob()
      .then(({ job }) => {
        if (!cancelled && job) void attachToJob(job);
      })
      .catch(() => undefined)
      .finally(() => {
        if (!cancelled) setRestoring(false);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleClone(values: CloneFormValues) {
    const normalizedUrls = values.urls.map(normalizeCloneUrl);
    const groups = groupUrlsBySite(normalizedUrls);
    if (!groups.length) {
      showToast("No valid URLs to clone");
      return;
    }

    const allUrls = groups.flatMap((group) => group.urls.map(normalizeCloneUrl));
    let job: CloneJobSummary;
    try {
      job = await startCloneJob({ urls: allUrls, maxPages: 50 });
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not start clone");
      return;
    }
    await attachToJob(job);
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
            {view === "form" && !restoring && <CloneForm onSubmit={handleClone} />}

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
