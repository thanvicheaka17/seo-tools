import { useEffect, useState, type ReactNode } from "react";
import { displayClonePercent } from "~/lib/clone-progress";
import {
  batchElapsedMs,
  formatDuration,
  siteElapsedLabel,
} from "~/lib/clone-timing";
import { downloadCloneZip, openClonePreview } from "~/lib/api";
import type { CloneSiteProgress } from "~/lib/types";
import { useToast } from "../toast";
import { Badge } from "../ui/badge";
import { Button } from "../ui/button";
import { Card } from "../ui/card";

function downloadButtonLabel(
  busy: boolean,
  downloaded: boolean,
  idle: string,
  busyText = "Preparing…",
) {
  if (busy) return busyText;
  if (downloaded) return "Downloaded";
  return idle;
}

function BatchStatCard({
  label,
  value,
  icon,
}: {
  label: string;
  value: string | number;
  icon: ReactNode;
}) {
  return (
    <Card padding="md" className="border-border bg-surface-raised">
      <div className="flex items-center gap-3">
        <span
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-border text-foreground-muted"
          aria-hidden
        >
          {icon}
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-foreground-muted">
            {label}
          </p>
        </div>
        <p className="text-2xl font-semibold tabular-nums tracking-tight text-foreground">
          {value}
        </p>
      </div>
    </Card>
  );
}

function IconStack({ className = "h-[18px] w-[18px]" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M4.5 9.75 12 5.25l7.5 4.5-7.5 4.5-7.5-4.5Z"
      />
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="m4.5 14.25 7.5 4.5 7.5-4.5"
      />
    </svg>
  );
}

function IconCheckCircle({ className = "h-[18px] w-[18px]" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M9 12.75 11.25 15 15 9.75M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z"
      />
    </svg>
  );
}

function IconActivity({ className = "h-[18px] w-[18px]" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M3.75 13.5h3l2.25-6 3 12 2.25-9 1.5 3h4.5"
      />
    </svg>
  );
}

function IconTimer({ className = "h-[18px] w-[18px]" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M12 6v6l3.75 2.25M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z"
      />
    </svg>
  );
}

function statusLabel(site: CloneSiteProgress): string {
  if (site.status === "waiting") return "Queued";
  if (site.status === "error") return "Failed";
  if (site.status === "complete") return "Done";
  if (site.pagesVisited === 0 && site.filesDownloaded === 0) return "Connecting";
  if (site.filesDownloaded > 0 && site.pagesVisited <= 1) return "Downloading assets";
  return "Crawling pages";
}

function statusBadgeTone(site: CloneSiteProgress): "green" | "amber" | "red" | "indigo" | "slate" {
  if (site.status === "complete") return "green";
  if (site.status === "error") return "red";
  if (site.status === "waiting") return "slate";
  return "indigo";
}

function progressPercent(site: CloneSiteProgress): number {
  return displayClonePercent(site);
}

function countsLabel(site: CloneSiteProgress): string | null {
  if (site.pagesVisited === 0 && site.filesDownloaded === 0) return null;
  const pages = site.pagesVisited;
  const files = site.filesDownloaded;
  return `${pages} page${pages === 1 ? "" : "s"} · ${files} file${files === 1 ? "" : "s"}`;
}

function canDownloadSite(site: CloneSiteProgress): boolean {
  return (
    site.status === "complete" &&
    !site.error &&
    site.downloadable !== false &&
    site.filesDownloaded > 0
  );
}

/** Folder hostname to request for ZIP download (final host after redirect). */
function downloadHostForSite(site: CloneSiteProgress): string {
  return site.finalHostname || site.hostname;
}

function siteTitle(site: CloneSiteProgress): string {
  if (site.finalHostname && site.finalHostname !== site.hostname) {
    return `${site.hostname} → ${site.finalHostname}`;
  }
  return site.hostname;
}

type BarMode = "queued" | "active" | "complete" | "error";

function progressBarMode(site: CloneSiteProgress): BarMode {
  if (site.status === "error") return "error";
  if (site.status === "complete") return "complete";
  if (site.status === "waiting") return "queued";
  if (site.status === "running") return "active";
  return "queued";
}

function barFillPercent(site: CloneSiteProgress, mode: BarMode): number {
  if (mode === "complete") return 100;
  if (mode === "active") return Math.min(100, Math.max(1, progressPercent(site) || 1));
  return 0;
}

function barLabelPercent(site: CloneSiteProgress, mode: BarMode): string | null {
  if (mode === "queued" || mode === "error") return null;
  if (mode === "complete") return "100%";
  return `${barFillPercent(site, mode)}%`;
}

function SiteProgressBar({
  site,
  size = "sm",
}: {
  site: CloneSiteProgress;
  size?: "sm" | "md";
}) {
  const mode = progressBarMode(site);
  const fill = barFillPercent(site, mode);
  const label = barLabelPercent(site, mode);
  const showFill = mode === "active" || mode === "complete";

  const fillClass =
    mode === "complete" ? "bg-emerald-500" : mode === "error" ? "bg-red-500" : "bg-brand";

  const barHeight = size === "md" ? "h-4" : "h-3.5";

  return (
    <div className={`relative ${barHeight} w-full overflow-hidden rounded-full bg-surface-overlay`}>
      {mode === "queued" && (
        <div className="h-full w-0 rounded-full bg-foreground-subtle/30" />
      )}
      {showFill && (
        <div
          className={`absolute inset-y-0 left-0 rounded-full transition-[width] duration-300 ease-out ${fillClass}`}
          style={{ width: `${fill}%` }}
        />
      )}
      {mode === "error" && <div className="absolute inset-0 rounded-full bg-red-500/20" />}
      {label && (
        <span
          className={`pointer-events-none absolute inset-0 z-10 flex items-center justify-center text-[10px] font-semibold tabular-nums tracking-wide ${mode === "complete" ? "text-white" : "text-white mix-blend-difference"
            }`}
        >
          {label}
        </span>
      )}
    </div>
  );
}

function accentClass(site: CloneSiteProgress): string {
  if (site.status === "complete") return "bg-emerald-500";
  if (site.status === "error") return "bg-red-500";
  if (site.status === "waiting") return "bg-foreground-subtle/40";
  return "bg-brand";
}

function MetricCell({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="px-3 py-2.5 text-center">
      <p className="text-sm font-semibold tabular-nums text-foreground">{value}</p>
      <p className="mt-0.5 text-[10px] font-medium uppercase tracking-wider text-foreground-subtle">
        {label}
      </p>
    </div>
  );
}

function CloneSiteCard({
  site,
  downloading,
  downloaded,
  onDownload,
  onPreview,
  now,
}: {
  site: CloneSiteProgress;
  downloading: string | null;
  downloaded: boolean;
  onDownload: () => void;
  onPreview: () => void;
  now: number;
}) {
  const ready = canDownloadSite(site);
  const busy = downloading === site.hostname;
  const counts = countsLabel(site);
  const failed = site.status === "error";
  const done = site.status === "complete";

  if (failed) {
    return (
      <article className="flex h-full flex-col overflow-hidden rounded-lg border border-red-500/20 bg-red-500/[0.03] shadow-sm dark:border-red-500/25 dark:bg-red-500/[0.06] dark:shadow-none">
        <div className="flex flex-1 flex-col p-4">
          <div className="mb-3 flex items-start justify-between gap-3">
            <h3
              className="min-w-0 truncate text-sm font-semibold text-foreground"
              title={siteTitle(site)}
            >
              {siteTitle(site)}
            </h3>
            <Badge tone="red">Failed</Badge>
          </div>
          <div className="flex flex-1 flex-col items-center justify-center rounded-lg border border-dashed border-red-500/25 bg-red-500/[0.04] px-4 py-5 text-center dark:bg-red-500/[0.03]">
            <span
              className="mb-2.5 flex h-9 w-9 items-center justify-center rounded-full bg-red-500/15 text-sm font-semibold text-red-500"
              aria-hidden
            >
              ✕
            </span>
            <p className="text-xs leading-relaxed text-red-700 dark:text-red-400">
              {site.error || "Clone failed - try again or check the URL."}
            </p>
          </div>
        </div>
      </article>
    );
  }

  return (
    <article className="flex h-full flex-col overflow-hidden rounded-lg border border-border/50 bg-surface-raised/40">
      <div className="flex flex-1 flex-col p-4">
        <div className="mb-3 flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h3 className="truncate text-sm font-semibold text-foreground" title={siteTitle(site)}>
              {siteTitle(site)}
            </h3>
            {counts && <p className="mt-1 text-xs text-foreground-subtle">{counts}</p>}
          </div>
          <Badge tone={statusBadgeTone(site)}>{statusLabel(site)}</Badge>
        </div>

        {done && site.truncated && (
          <p className="mb-3 rounded-lg bg-amber-500/10 px-3 py-2 text-xs text-amber-700 dark:text-amber-400">
            Stopped at {site.maxPages ?? 50} page limit - partial mirror
          </p>
        )}

        <div className="mb-3 grid w-full grid-cols-3 divide-x divide-border/50 overflow-hidden rounded-lg border border-border/40 bg-surface-overlay/30">
          <MetricCell label="Pages" value={site.pagesVisited || "-"} />
          <MetricCell label="Files" value={site.filesDownloaded || "-"} />
          <MetricCell label="Time" value={siteElapsedLabel(site, now)} />
        </div>

        <SiteProgressBar site={site} />
      </div>

      {ready && (
        <div className="grid w-full grid-cols-2 gap-2 border-t border-border/40 p-4 pt-3">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            className="flex w-full justify-center"
            onClick={onPreview}
          >
            Preview
          </Button>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            className="flex w-full justify-center"
            disabled={downloading !== null}
            onClick={onDownload}
          >
            {downloadButtonLabel(busy, downloaded, "Download")}
          </Button>
        </div>
      )}
    </article>
  );
}

function SingleCloneView({
  site,
  batchDone,
  downloading,
  downloaded,
  onDownload,
  onPreview,
  onNewClone,
  batchStartedAt,
  batchCompletedAt,
  now,
}: {
  site: CloneSiteProgress;
  batchDone: boolean;
  downloading: string | null;
  downloaded: boolean;
  onDownload: () => void;
  onPreview: () => void;
  onNewClone: () => void;
  batchStartedAt: number | null;
  batchCompletedAt: number | null;
  now: number;
}) {
  const counts = countsLabel(site);
  const ready = canDownloadSite(site);
  const running = site.status === "running";
  const failed = site.status === "error";
  const allFinished = site.status === "complete" || failed;
  const busy = downloading === site.hostname;

  return (
    <Card padding="none" className="mx-auto overflow-hidden">
      <div className="border-b border-border/60 px-5 py-5 sm:px-6">
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={statusBadgeTone(site)}>{statusLabel(site)}</Badge>
              {running && <span className="text-xs text-foreground-subtle">Keep this tab open</span>}
            </div>
            <h2 className="mt-3 truncate text-lg font-semibold tracking-tight text-foreground sm:text-xl" title={siteTitle(site)}>
              {siteTitle(site)}
            </h2>
            {counts && !failed && <p className="mt-1.5 text-sm text-foreground-muted">{counts}</p>}
            {!failed && (
              <p className="mt-1 text-xs text-foreground-subtle">
                Site time: {siteElapsedLabel(site, now)}
                {batchStartedAt != null && (
                  <>
                    {" · "}
                    Batch: {formatDuration(batchElapsedMs(batchStartedAt, batchCompletedAt, now) ?? 0)}
                  </>
                )}
              </p>
            )}
            {site.error && failed && (
              <div className="mt-4 rounded-lg border border-dashed border-red-500/25 bg-red-500/[0.04] px-4 py-5 text-center dark:bg-red-500/[0.03]">
                <span
                  className="mb-2.5 inline-flex h-10 w-10 items-center justify-center rounded-full bg-red-500/15 text-base font-semibold text-red-500"
                  aria-hidden
                >
                  ✕
                </span>
                <p className="text-sm leading-relaxed text-red-700 dark:text-red-400">{site.error}</p>
              </div>
            )}
          </div>

          {ready && (
            <div
              className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-emerald-500/15 text-lg text-emerald-500"
              aria-hidden
            >
              ✓
            </div>
          )}
        </div>
      </div>

      <div className="space-y-5 px-5 py-5 sm:px-6">
        {(running || ready) && <SiteProgressBar site={site} size="md" />}

        <div className="flex flex-col gap-2 sm:flex-row sm:justify-end">
          {ready && (
            <Button variant="secondary" size="lg" onClick={onPreview}>
              Preview
            </Button>
          )}
          {ready && (
            <Button
              variant="primary"
              size="lg"
              className="sm:min-w-[10rem]"
              disabled={downloading !== null}
              onClick={onDownload}
            >
              {downloadButtonLabel(busy, downloaded, "Download", "Preparing...")}
            </Button>
          )}
          {batchDone && allFinished && (
            <Button variant="ghost" size="lg" onClick={onNewClone}>
              Clone another
            </Button>
          )}
        </div>
      </div>
    </Card>
  );
}

interface CloneBatchViewProps {
  sites: CloneSiteProgress[];
  batchDone: boolean;
  batchStartedAt: number | null;
  batchCompletedAt: number | null;
  onNewClone: () => void;
}

export function CloneBatchView({
  sites,
  batchDone,
  batchStartedAt,
  batchCompletedAt,
  onNewClone,
}: CloneBatchViewProps) {
  const { showToast } = useToast();
  const [downloading, setDownloading] = useState<string | "all" | null>(null);
  const [downloaded, setDownloaded] = useState<Set<string>>(() => new Set());
  const [batchDownloaded, setBatchDownloaded] = useState(false);
  const [now, setNow] = useState(() => Date.now());

  const batchKey = sites.map((s) => s.hostname).join("|");

  useEffect(() => {
    setDownloaded(new Set());
    setBatchDownloaded(false);
    setDownloading(null);
  }, [batchKey]);

  useEffect(() => {
    if (batchDone) return;
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [batchDone]);

  const totalElapsed = batchElapsedMs(batchStartedAt, batchCompletedAt, now);

  const single = sites.length === 1;
  const site = sites[0];
  const successful = sites.filter(canDownloadSite);
  const doneCount = sites.filter((row) => row.status === "complete" || row.status === "error").length;
  const allFinished =
    sites.length > 0 && sites.every((row) => row.status === "complete" || row.status === "error");
  const anyDone = doneCount > 0;

  const runningCount = sites.filter((row) => row.status === "running").length;
  const failedCount = sites.filter((row) => row.status === "error").length;

  const stayOnPageNotice = !batchDone ? (
    <div
      role="status"
      className="rounded-lg border border-border bg-surface-raised px-4 py-3 text-sm text-foreground-muted"
    >
      Clone runs on the server - you can refresh or leave this page and come back to see progress.
    </div>
  ) : null;

  async function handleDownload(hostnames: string[], key: string | "all") {
    if (!hostnames.length) {
      showToast("Nothing to download");
      return;
    }

    setDownloading(key);
    try {
      await downloadCloneZip(hostnames);
      showToast("Download started");
      setDownloaded((prev) => {
        const next = new Set(prev);
        if (key === "all") {
          for (const row of successful) next.add(row.hostname);
        } else {
          next.add(key);
        }
        return next;
      });
      if (key === "all") setBatchDownloaded(true);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Download failed");
    } finally {
      setDownloading(null);
    }
  }

  function handlePreview(hostname: string) {
    openClonePreview(hostname);
  }

  if (single && site) {
    return (
      <div className="space-y-4">
        {stayOnPageNotice}
        <SingleCloneView
          site={site}
          batchDone={batchDone}
          downloading={downloading}
          downloaded={downloaded.has(site.hostname)}
          onDownload={() =>
            void handleDownload([downloadHostForSite(site)], site.hostname)
          }
          onPreview={() => handlePreview(downloadHostForSite(site))}
          onNewClone={onNewClone}
          batchStartedAt={batchStartedAt}
          batchCompletedAt={batchCompletedAt}
          now={now}
        />
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {stayOnPageNotice}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-lg font-semibold text-foreground">Cloning progress</h2>
            {allFinished ? (
              <Badge tone={failedCount > 0 ? "amber" : "green"}>
                {failedCount > 0 ? `${failedCount} failed` : "All done"}
              </Badge>
            ) : (
              <Badge tone="indigo">In progress</Badge>
            )}
          </div>
          <p className="mt-1 text-sm text-foreground-muted">
            {allFinished
              ? "Each site finished - download individually or as one ZIP"
              : anyDone
                ? `${doneCount} of ${sites.length} done - download finished sites anytime`
                : "Cloning in parallel…"}
            {totalElapsed != null && (
              <>
                {" · "}
                <span className="font-medium tabular-nums text-foreground">
                  Total {formatDuration(totalElapsed)}
                </span>
              </>
            )}
          </p>
        </div>

        {batchDone && allFinished && successful.length > 1 && (
          <Button
            variant="primary"
            size="sm"
            disabled={downloading !== null}
            onClick={() =>
              void handleDownload(
                successful.map(downloadHostForSite),
                "all",
              )
            }
          >
            {downloadButtonLabel(downloading === "all", batchDownloaded, "Download All")}
          </Button>
        )}
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <BatchStatCard label="Total" value={sites.length} icon={<IconStack />} />
        <BatchStatCard label="Done" value={doneCount} icon={<IconCheckCircle />} />
        <BatchStatCard label="Active" value={runningCount} icon={<IconActivity />} />
        <BatchStatCard
          label="Elapsed"
          value={totalElapsed != null ? formatDuration(totalElapsed) : "-"}
          icon={<IconTimer />}
        />
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 md:grid-cols-3 2xl:grid-cols-4">
        {sites.map((row) => (
          <CloneSiteCard
            key={row.hostname}
            site={row}
            downloading={downloading}
            downloaded={downloaded.has(row.hostname)}
            now={now}
            onDownload={() =>
              void handleDownload([downloadHostForSite(row)], row.hostname)
            }
            onPreview={() => handlePreview(downloadHostForSite(row))}
          />
        ))}
      </div>

      {batchDone && allFinished && (
        <div className="flex justify-center">
          <Button variant="ghost" onClick={onNewClone}>
            Clone another batch
          </Button>
        </div>
      )}
    </div>
  );
}
