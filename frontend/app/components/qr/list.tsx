import { useEffect, useMemo, useState } from "react";
import { deleteQr, downloadQrImage, fetchQrImage, getQrAnalytics } from "~/lib/api";
import type { QRAnalyticsResponse, QRResponse } from "~/lib/types";
import { useConfirm } from "../confirm-dialog";
import { useToast } from "../toast";
import { Badge } from "../ui/badge";
import { Button } from "../ui/button";
import { CardHeader } from "../ui/card";
import { EmptyState } from "../ui/empty-state";
import { Input } from "../ui/input";
import { Skeleton, SkeletonArea } from "../ui/skeleton";

interface QrListProps {
  qrCodes: QRResponse[];
  onChanged: () => Promise<void>;
}

export function QrList({ qrCodes, onChanged }: QrListProps) {
  const { showToast } = useToast();
  const confirm = useConfirm();
  const [search, setSearch] = useState("");
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [analytics, setAnalytics] = useState<Record<number, QRAnalyticsResponse[]>>({});
  const [loadingAnalytics, setLoadingAnalytics] = useState<number | null>(null);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return qrCodes;
    return qrCodes.filter(
      (qr) =>
        String(qr.id).includes(q) ||
        qr.content.toLowerCase().includes(q),
    );
  }, [search, qrCodes]);

  async function handleDelete(qrId: number) {
    const confirmed = await confirm({
      title: "Delete QR code",
      message: `Delete QR code #${qrId}? This cannot be undone.`,
      confirmLabel: "Delete",
      variant: "danger",
    });
    if (!confirmed) return;
    try {
      await deleteQr(qrId);
      showToast("QR code deleted", "success");
      await onChanged();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Delete failed", "error");
    }
  }

  async function handleDownload(qrId: number) {
    try {
      await downloadQrImage(qrId);
      showToast("Download started", "success");
      await onChanged();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Download failed", "error");
    }
  }

  async function handleShowAnalytics(qrId: number) {
    if (expandedId === qrId) {
      setExpandedId(null);
      return;
    }
    setExpandedId(qrId);
    if (analytics[qrId]) return;

    setLoadingAnalytics(qrId);
    try {
      const data = await getQrAnalytics(qrId);
      setAnalytics((prev) => ({ ...prev, [qrId]: data }));
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to load analytics", "error");
    } finally {
      setLoadingAnalytics(null);
    }
  }

  return (
    <section className="mb-6">
      <CardHeader
        action={
          <div className="flex gap-2">
            <Input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Filter..."
              className="min-w-[160px] py-2 sm:min-w-[200px]"
            />
            <Button size="sm" onClick={() => setSearch("")}>
              Clear
            </Button>
          </div>
        }
      />

      {!filtered.length ? (
        <EmptyState message="No QR codes found" />
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 md:grid-cols-3 2xl:grid-cols-4">
          {filtered.map((qr) => (
            <QrCard
              key={qr.id}
              qr={qr}
              expanded={expandedId === qr.id}
              analytics={analytics[qr.id]}
              loadingAnalytics={loadingAnalytics === qr.id}
              onDownload={() => handleDownload(qr.id)}
              onToggleAnalytics={() => handleShowAnalytics(qr.id)}
              onDelete={() => handleDelete(qr.id)}
            />
          ))}
        </div>
      )}
    </section>
  );
}

function QrCard({
  qr,
  expanded,
  analytics,
  loadingAnalytics,
  onDownload,
  onToggleAnalytics,
  onDelete,
}: {
  qr: QRResponse;
  expanded: boolean;
  analytics?: QRAnalyticsResponse[];
  loadingAnalytics: boolean;
  onDownload: () => void;
  onToggleAnalytics: () => void;
  onDelete: () => void;
}) {
  const scanCount = analytics?.length;

  return (
    <article className="flex flex-col rounded-lg border border-border bg-surface-raised p-4 shadow-sm transition hover:border-border-subtle dark:bg-surface-raised dark:shadow-none">
      <div className="mb-3 flex items-center justify-center rounded-lg border border-border bg-surface-overlay p-3">
        <QrImage qrId={qr.id} alt={`QR code for ${qr.content}`} />
      </div>

      <div className="mb-3 flex items-start justify-between gap-2">
        <Badge tone="indigo">QR #{qr.id}</Badge>
        <span className="shrink-0 rounded-lg bg-surface-overlay px-2.5 py-1 text-xs font-bold text-foreground">
          {qr.downloads} {qr.downloads === 1 ? "download" : "downloads"}
        </span>
      </div>

      <p className="mb-4 line-clamp-2 text-sm text-foreground-muted" title={qr.content}>
        {qr.content}
      </p>

      <dl className="mb-4 grid grid-cols-2 gap-2 text-xs">
        <InfoCell label="Created" value={fmtDate(qr.createdAt)} />
        <InfoCell
          label="Scans"
          value={scanCount !== undefined ? String(scanCount) : expanded ? "…" : "-"}
        />
      </dl>

      <div className="mt-auto flex flex-wrap gap-1.5 border-t border-border pt-3">
        <Button size="sm" onClick={onDownload}>
          Download
        </Button>
        <Button size="sm" variant="danger-soft" onClick={onDelete}>
          Delete
        </Button>
      </div>

      {expanded && (
        <div className="mt-3 rounded-lg border border-border bg-surface-inset p-3">
          <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-foreground-subtle">
            Scan Analytics
          </p>
          {loadingAnalytics ? (
            <SkeletonArea label="Loading analytics" className="space-y-2">
              <Skeleton className="h-10" />
              <Skeleton className="h-10" />
            </SkeletonArea>
          ) : analytics?.length ? (
            <ul className="space-y-2">
              {analytics.map((event) => (
                <li
                  key={event.id}
                  className="rounded-lg border border-border bg-surface-inset px-3 py-2 text-xs"
                >
                  <div className="flex items-center justify-between gap-2 text-foreground-muted">
                    <span>{event.country ?? "Unknown"}</span>
                    <span className="text-foreground-subtle">
                      {event.createdAt ? new Date(event.createdAt).toLocaleString() : "-"}
                    </span>
                  </div>
                  {event.ip && (
                    <p className="mt-1 font-mono text-foreground-subtle">{event.ip}</p>
                  )}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-foreground-muted">No scan events yet</p>
          )}
        </div>
      )}
    </article>
  );
}

function QrImage({ qrId, alt }: { qrId: number; alt: string }) {
  const { showToast } = useToast();
  const [src, setSrc] = useState<string | null>(null);

  useEffect(() => {
    let objectUrl: string | null = null;
    let cancelled = false;

    void fetchQrImage(qrId)
      .then((blob) => {
        if (cancelled) return;
        objectUrl = URL.createObjectURL(blob);
        setSrc(objectUrl);
      })
      .catch((err) => {
        if (!cancelled) {
          showToast(err instanceof Error ? err.message : "Failed to load QR image", "error");
        }
      });

    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [qrId, showToast]);

  if (!src) {
    return <Skeleton className="h-32 w-32" />;
  }

  return <img src={src} alt={alt} className="h-32 w-32 object-contain" />;
}

function InfoCell({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-border bg-surface-inset px-3 py-2">
      <p className="text-xs uppercase tracking-wide text-foreground-subtle">{label}</p>
      <p className="mt-1 truncate text-sm text-foreground" title={value}>
        {value}
      </p>
    </div>
  );
}

function fmtDate(val: string | null) {
  if (!val) return "-";
  return new Date(val).toLocaleDateString();
}
