import { useEffect, useRef, useState } from "react";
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

// Jobs listed on the page, so a refresh re-attaches to all of them (the API only
// reports the newest one).
const JOBS_STORAGE_KEY = "clone-jobs";

function loadStoredJobs(): CloneJobSummary[] {
  try {
    const parsed = JSON.parse(sessionStorage.getItem(JOBS_STORAGE_KEY) ?? "[]");
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function saveStoredJobs(jobs: CloneJobSummary[]) {
  try {
    sessionStorage.setItem(JOBS_STORAGE_KEY, JSON.stringify(jobs));
  } catch {
    // Storage is blocked: a refresh only restores the newest job.
  }
}

/**
 * All jobs as one list of sites, newest job first. A site cloned again only shows
 * its newest run.
 */
function mergeSites(
  jobs: CloneJobSummary[],
  progress: Record<string, CloneSiteProgress[]>,
): CloneSiteProgress[] {
  const merged: CloneSiteProgress[] = [];
  for (const job of jobs) {
    for (const site of progress[job.jobId] ?? initialSites(job.hostnames)) {
      if (findSiteIndex(merged, site.hostname) === -1) merged.push(site);
    }
  }
  return merged;
}

/** Start of the newest run of overlapping jobs, so idle time between clones isn't counted. */
function overlappingStart(jobs: CloneJobSummary[]): number | null {
  let start: number | null = null;
  for (const job of [...jobs].sort((a, b) => b.createdAt - a.createdAt)) {
    if (start === null || !job.done || (job.finishedAt ?? 0) >= start) start = job.createdAt;
  }
  return start;
}

interface CloneJobFollowerProps {
  job: CloneJobSummary;
  onProgress: (jobId: string, sites: CloneSiteProgress[]) => void;
  onFinished: (jobId: string, finishedAt: number) => void;
  onRemove: (jobId: string) => void;
}

/** Follows one job's event stream; renders nothing. Needs a ``jobId`` key: it never switches jobs. */
function CloneJobFollower({ job, onProgress, onFinished, onRemove }: CloneJobFollowerProps) {
  const { showToast } = useToast();
  const sitesRef = useRef<CloneSiteProgress[]>(initialSites(job.hostnames));
  const lastEventAtRef = useRef<number | null>(null);

  function flushSites(urgent = false) {
    const publish = () => onProgress(job.jobId, [...sitesRef.current]);
    if (urgent) flushSync(publish);
    else publish();
  }

  // When returning to this tab, paint any progress that arrived while hidden.
  useEffect(() => {
    if (job.done) return;

    const onVisibility = () => {
      if (document.visibilityState === "visible") flushSites(true);
    };
    document.addEventListener("visibilitychange", onVisibility);
    return () => document.removeEventListener("visibilitychange", onVisibility);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [job.done]);

  function handleStreamEvent(event: CloneStreamEvent) {
    sitesRef.current = applyStreamEvent(sitesRef.current, event);
    if (event.ts) lastEventAtRef.current = event.ts;

    const terminal = event.type === "site_complete" || event.type === "batch_complete";
    // While the tab is hidden, keep updating the ref but skip expensive paints.
    if (document.visibilityState === "hidden" && !terminal) return;

    flushSites(
      event.type === "site_complete" ||
        event.type === "site_progress" ||
        event.type === "site_start",
    );
  }

  function finishBatch(message?: string) {
    flushSites(true);
    onFinished(job.jobId, lastEventAtRef.current ?? Date.now());
    if (message) showToast(message);
  }

  /** Follow the stream, reconnecting if the connection drops. */
  async function follow(signal: AbortSignal) {
    for (let attempt = 0; ; attempt++) {
      // Each connection replays the whole job, so start from a clean slate.
      sitesRef.current = initialSites(job.hostnames);
      try {
        await streamCloneJob(job.jobId, handleStreamEvent, signal);
        if (signal.aborted) return;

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
        if (signal.aborted) return;
        const status = errorStatus(err);
        if (status === 404) {
          // Expired, or the server restarted. Only worth a message if we were watching it.
          if (attempt > 0) {
            showToast("Clone job was lost (the server restarted) - start it again");
          }
          onRemove(job.jobId);
          return;
        }
        // Clone errors reported by the job itself are final.
        if (status === 500 || status === 401 || status === 403 || attempt >= MAX_RECONNECTS) {
          const message = err instanceof Error ? err.message : "Clone failed";
          sitesRef.current = sitesRef.current.map((site) =>
            isTerminal(site) ? site : { ...site, status: "error", error: message },
          );
          finishBatch(message);
          return;
        }
        // Network blip: the job keeps running server-side; reconnect and replay.
        await new Promise((resolve) => setTimeout(resolve, RECONNECT_DELAY_MS));
        if (signal.aborted) return;
      }
    }
  }

  // Unmounting only detaches the viewer; the clone keeps running on the server.
  useEffect(() => {
    const controller = new AbortController();
    void follow(controller.signal);
    return () => controller.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return null;
}

export default function ClonePage() {
  const { showToast } = useToast();
  const [restoring, setRestoring] = useState(true);
  const [jobs, setJobs] = useState<CloneJobSummary[]>([]); // Newest first.
  const [progress, setProgress] = useState<Record<string, CloneSiteProgress[]>>({});

  // On load (e.g. after a refresh), re-attach to clones that are still running
  // or finished recently.
  useEffect(() => {
    let cancelled = false;
    const stored = loadStoredJobs();
    getActiveCloneJob()
      .then(({ job }) => job)
      .catch(() => null)
      .then((latest) => {
        if (cancelled) return;
        setJobs(
          latest ? [latest, ...stored.filter((job) => job.jobId !== latest.jobId)] : stored,
        );
        setRestoring(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!restoring) saveStoredJobs(jobs);
  }, [jobs, restoring]);

  function handleProgress(jobId: string, sites: CloneSiteProgress[]) {
    setProgress((prev) => ({ ...prev, [jobId]: sites }));
  }

  function handleFinished(jobId: string, finishedAt: number) {
    setJobs((prev) =>
      prev.map((job) => (job.jobId === jobId ? { ...job, done: true, finishedAt } : job)),
    );
  }

  function handleRemove(jobId: string) {
    void dismissCloneJob(jobId).catch(() => undefined);
    setJobs((prev) => prev.filter((job) => job.jobId !== jobId));
  }

  const sites = mergeSites(jobs, progress);
  const allDone = jobs.every((job) => job.done);

  async function handleClone(values: CloneFormValues) {
    const groups = groupUrlsBySite(values.urls.map(normalizeCloneUrl));
    if (!groups.length) {
      showToast("No valid URLs to clone");
      return;
    }

    // Two jobs on the same site would write to the same folder, so skip sites
    // that are still being cloned.
    const runningHosts = jobs.filter((job) => !job.done).flatMap((job) => job.hostnames);
    const fresh = groups.filter(
      (group) => !runningHosts.some((host) => siteKeysMatch(host, group.hostname)),
    );
    if (!fresh.length) {
      showToast("Already cloning - add another URL to clone next");
      return;
    }

    let job: CloneJobSummary;
    try {
      job = await startCloneJob({ urls: fresh.flatMap((group) => group.urls), maxPages: 50 });
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not start clone");
      return;
    }
    setJobs((prev) => [job, ...prev]);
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
            {!restoring && <CloneForm onSubmit={handleClone} compact={jobs.length > 0} />}

            {!allDone && (
              <div
                role="status"
                className="rounded-lg border border-border bg-surface-raised px-4 py-3 text-sm text-foreground-muted"
              >
                Clones run on the server - you can start another, refresh or leave this page and
                come back to see progress.
              </div>
            )}

            {jobs.map((job) => (
              <CloneJobFollower
                key={job.jobId}
                job={job}
                onProgress={handleProgress}
                onFinished={handleFinished}
                onRemove={handleRemove}
              />
            ))}

            {sites.length > 0 && (
              <CloneBatchView
                sites={sites}
                batchDone={allDone}
                batchStartedAt={overlappingStart(jobs)}
                batchCompletedAt={
                  allDone ? Math.max(...jobs.map((job) => job.finishedAt ?? job.createdAt)) : null
                }
                onDismiss={() => jobs.forEach((job) => handleRemove(job.jobId))}
              />
            )}
          </div>
        </AppShell>
      </ToolAccessRoute>
    </ProtectedRoute>
  );
}
