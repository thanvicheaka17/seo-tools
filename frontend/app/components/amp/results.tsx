import { useEffect, useState } from "react";
import { downloadAmpUploadZip, openAmpPreview } from "~/lib/api";
import type { AmpSiteProcessResult, AmpValidationResult } from "~/lib/types";
import { useToast } from "../toast";
import { Badge } from "../ui/badge";
import { Button } from "../ui/button";
import { Card, CardHeader, StatCard } from "../ui/card";
import { EmptyState } from "../ui/empty-state";
import type { AmpRunResult } from "~/lib/types";

function downloadButtonLabel(busy: boolean, downloaded: boolean, idle: string, busyText = "Downloading…") {
  if (busy) return busyText;
  if (downloaded) return "Downloaded";
  return idle;
}

interface AmpResultsProps {
  result: AmpRunResult | null;
}

function statusBadgeTone(status: string, siteError?: string): "green" | "amber" | "red" | "slate" {
  if (siteError || status === "FAIL" || status === "ERROR" || status === "OOM") return "red";
  if (status === "PASS") return "green";
  return "slate";
}

function statusLabel(status: string, siteError?: string): string {
  if (siteError || status === "FAIL" || status === "ERROR" || status === "OOM") return "Failed";
  if (status === "PASS") return "Done";
  return status;
}

function formatBytes(bytes?: number): string {
  if (bytes == null) return "-";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function ValidationErrorTable({ validation }: { validation: AmpValidationResult }) {
  return (
    <div className="space-y-3">
      {validation.message && (
        <p className="rounded-lg bg-red-500/10 px-3 py-2 text-sm text-red-600 dark:text-red-400">
          {validation.message}
        </p>
    )}
      {validation.errors.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-border/50">
          <table className="w-full min-w-[480px] text-left text-sm">
            <thead className="bg-surface-overlay/80">
              <tr className="text-[11px] font-semibold uppercase tracking-wide text-foreground-subtle">
                <th className="px-3 py-2">Line</th>
                <th className="px-3 py-2">Code</th>
                <th className="px-3 py-2">Message</th>
              </tr>
            </thead>
            <tbody>
              {validation.errors.map((err, i) => (
                <tr key={`${err.line}-${err.code}-${i}`} className="border-t border-border/40">
                  <td className="px-3 py-2 font-mono text-xs text-foreground-muted">
                    {err.line ?? "-"}:{err.col ?? "-"}
                  </td>
                  <td className="px-3 py-2 font-mono text-xs text-foreground">{err.code || "-"}</td>
                  <td className="px-3 py-2 text-foreground-muted">{err.message}</td>
                </tr>
            ))}
            </tbody>
          </table>
        </div>
    )}
    </div>
);
}

function ValidationDetails({ validation }: { validation: AmpValidationResult }) {
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <Badge tone={statusBadgeTone(validation.status)}>{statusLabel(validation.status)}</Badge>
        <span className="text-sm text-foreground-muted">
          {validation.errorCount} error{validation.errorCount === 1 ? "" : "s"}
          {validation.warningCount > 0 &&
            ` · ${validation.warningCount} warning${validation.warningCount === 1 ? "" : "s"}`}
          {validation.ignoredCssCount != null && validation.ignoredCssCount > 0 &&
            ` · ${validation.ignoredCssCount} CSS ignored`}
          {validation.fileSizeBytes != null && ` · ${formatBytes(validation.fileSizeBytes)}`}
        </span>
      </div>
      <ValidationErrorTable validation={validation} />
    </div>
);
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

function SiteResultCard({
  site,
  sessionId,
  onDownload,
  downloading,
  downloaded,
}: {
  site: AmpSiteProcessResult;
  sessionId?: string;
  onDownload: (hostname: string) => void;
  downloading: string | null;
  downloaded: boolean;
}) {
  const canDownload = Boolean(sessionId && site.fix && !site.error);
  const validation = site.validation;
  const status = validation?.status ?? (site.error ? "ERROR" : "UNKNOWN");
  const hasErrors = Boolean(validation?.errors.length);
  const busy = downloading === site.hostname;

  return (
    <article className="flex h-full flex-col overflow-hidden rounded-lg border border-border/50 bg-surface-raised">

      <div className="flex flex-1 flex-col p-4">
        <div className="mb-3 flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h3
              className="truncate text-sm font-semibold text-foreground"
              title={site.hostname}
            >
              {site.hostname}
            </h3>
            {validation && (
              <p className="mt-1 text-xs text-foreground-subtle">
                {validation.errorCount === 0
                  ? "No validation errors"
                  : `${validation.errorCount} error${validation.errorCount === 1 ? "" : "s"}`}
                {validation.warningCount > 0 &&
                  ` · ${validation.warningCount} warning${validation.warningCount === 1 ? "" : "s"}`}
              </p>
          )}
          </div>
          <Badge tone={statusBadgeTone(status, site.error)}>{statusLabel(status, site.error)}</Badge>
        </div>

        {site.error && (
          <p className="mb-3 rounded-lg bg-red-500/10 px-3 py-2 text-xs text-red-600 dark:text-red-400">
            {site.error}
          </p>
      )}

        {site.fix && (
          <div className="grid w-full grid-cols-3 divide-x divide-border/50 overflow-hidden rounded-lg border border-border/40 bg-surface-overlay/30">
            <MetricCell label="HTML" value={formatBytes(site.fix.htmlSizeBytes)} />
            <MetricCell label="Copied" value={site.fix.assetsCopied} />
            <MetricCell label="Missing" value={site.fix.assetsMissing} />
          </div>
      )}

        {validation && hasErrors && (
          <div className="mt-3">
            <ValidationErrorTable validation={validation} />
          </div>
      )}
      </div>

      {canDownload && sessionId && (
        <div className="grid w-full grid-cols-2 gap-2 border-t border-border/40 p-4 pt-3">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            className="flex w-full justify-center"
            onClick={() => openAmpPreview(sessionId, site.hostname)}
          >
            Preview
          </Button>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            className="flex w-full justify-center"
            disabled={busy}
            onClick={() => onDownload(site.hostname)}
          >
            {downloadButtonLabel(busy, downloaded, "Download")}
          </Button>
        </div>
    )}
    </article>
);
}

export function AmpResults({ result }: AmpResultsProps) {
  const { showToast } = useToast();
  const [downloading, setDownloading] = useState<string | null>(null);
  const [downloaded, setDownloaded] = useState<Set<string>>(() => new Set());
  const [batchDownloaded, setBatchDownloaded] = useState(false);

  const sessionId = result?.mode === "upload" ? result.data.sessionId : undefined;

  useEffect(() => {
    setDownloaded(new Set());
    setBatchDownloaded(false);
    setDownloading(null);
  }, [sessionId]);

  if (!result) {
    return (
      <EmptyState message="Upload an HTML or ZIP file to convert and validate, or paste AMP HTML to check it." />
  );
  }

  function markDownloaded(hostnames: string[], batch = false) {
    setDownloaded((prev) => {
      const next = new Set(prev);
      for (const hostname of hostnames) next.add(hostname);
      return next;
    });
    if (batch) setBatchDownloaded(true);
  }

  async function handleDownload(sessionId: string, hostname: string) {
    setDownloading(hostname);
    try {
      await downloadAmpUploadZip(sessionId, [hostname]);
      markDownloaded([hostname]);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Download failed");
    } finally {
      setDownloading(null);
    }
  }

  if (result.mode === "html") {
    return (
      <section className="space-y-6">
        <Card>
          <CardHeader title="Validation result" />
          <ValidationDetails validation={result.data} />
        </Card>
      </section>
  );
  }

  const { data } = result;
  const downloadable = data.results.filter((r) => r.fix && !r.error).map((r) => r.hostname);
  const batchBusy = downloading === "__batch__";
  const batchIdle =
    downloadable.length > 1 ? "Download All" : "Download";

  async function handleBatchDownload() {
    if (!downloadable.length) return;
    setDownloading("__batch__");
    try {
      await downloadAmpUploadZip(data.sessionId, downloadable);
      markDownloaded(downloadable, true);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Download failed");
    } finally {
      setDownloading(null);
    }
  }

  return (
    <section className="space-y-5">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-lg font-semibold text-foreground">Results</h2>
            {data.ok ? (
              <Badge tone="green">All passed</Badge>
          ) : (
              <Badge tone="red">{data.failed} failed</Badge>
          )}
          </div>
          {data.filename && (
            <p className="mt-1 text-sm text-foreground-muted">
              {data.filename}
              {data.fileType ? ` · ${data.fileType.toUpperCase()}` : ""}
            </p>
        )}
        </div>

        {downloadable.length > 0 && (
          <Button
            type="button"
            variant="primary"
            size="sm"
            disabled={batchBusy}
            onClick={handleBatchDownload}
          >
            {downloadButtonLabel(batchBusy, batchDownloaded, batchIdle)}
          </Button>
      )}
      </div>

      <div className="grid grid-cols-3 gap-3">
        <StatCard label="Processed" value={data.total} />
        <StatCard label="Passed" value={data.passed} />
        <StatCard label="Failed" value={data.failed} />
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 md:grid-cols-3 2xl:grid-cols-4">
        {data.results.map((site) => {
          const hasErrorDetails = Boolean(site.validation?.errors.length);
          return (
            <div
              key={site.hostname}
              className={hasErrorDetails ? "col-span-1 sm:col-span-2 md:col-span-3 2xl:col-span-4" : undefined}
            >
              <SiteResultCard
                site={site}
                sessionId={data.sessionId}
                onDownload={(hostname) => void handleDownload(data.sessionId, hostname)}
                downloading={downloading}
                downloaded={downloaded.has(site.hostname)}
              />
            </div>
        );
        })}
      </div>
    </section>
);
}
