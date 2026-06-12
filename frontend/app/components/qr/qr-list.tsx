import { useState } from "react";
import { deleteQr, getQrAnalytics, getQrDownloadUrl } from "~/lib/api";
import type { QRAnalyticsResponse, QRResponse } from "~/lib/types";
import { useToast } from "../toast";
import { Button } from "../ui/button";
import { EmptyState } from "../ui/empty-state";

interface QrListProps {
  qrCodes: QRResponse[];
  onChanged: () => Promise<void>;
}

export function QrList({ qrCodes, onChanged }: QrListProps) {
  const { showToast } = useToast();
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [analytics, setAnalytics] = useState<Record<number, QRAnalyticsResponse[]>>({});
  const [loadingAnalytics, setLoadingAnalytics] = useState<number | null>(null);

  async function handleDelete(qrId: number) {
    if (!window.confirm(`Delete QR code #${qrId}?`)) return;
    try {
      await deleteQr(qrId);
      showToast("Deleted");
      await onChanged();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Delete failed");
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
      showToast(err instanceof Error ? err.message : "Failed to load analytics");
    } finally {
      setLoadingAnalytics(null);
    }
  }

  function handleDownload(qrId: number) {
    window.open(getQrDownloadUrl(qrId), "_blank", "noopener,noreferrer");
  }

  return (
    <section>
      {!qrCodes.length ? (
        <EmptyState message="No QR codes yet — generate one above" />
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {qrCodes.map((qr) => (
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
  const imageUrl = getQrDownloadUrl(qr.id);

  return (
    <article className="flex flex-col rounded-xl border border-slate-800/80 bg-slate-900/70 p-4 shadow-sm transition hover:border-slate-700/80">
      <div className="mb-3 flex items-center justify-center rounded-lg border border-slate-800/80 bg-slate-800/60 p-3">
        <img
          src={imageUrl}
          alt={`QR code for ${qr.content}`}
          className="h-36 w-36 object-contain"
          loading="lazy"
        />
      </div>

      <div className="mb-3 flex items-start justify-between gap-2">
        <span className="font-mono text-xs font-semibold text-indigo-400">#{qr.id}</span>
        <span className="shrink-0 rounded-lg bg-slate-800/80 px-2.5 py-1 text-xs font-bold text-white">
          {qr.downloads} {qr.downloads === 1 ? "download" : "downloads"}
        </span>
      </div>

      <p className="mb-4 line-clamp-2 text-sm text-slate-300" title={qr.content}>
        {qr.content}
      </p>

      <p className="mb-4 text-xs text-slate-500">
        Created {qr.createdAt ? new Date(qr.createdAt).toLocaleString() : "—"}
      </p>

      <div className="mt-auto flex flex-wrap gap-1.5 border-t border-slate-800/80 pt-3">
        <Button size="sm" onClick={onDownload}>Download</Button>
        <Button size="sm" onClick={onToggleAnalytics}>
          {expanded ? "Hide" : "Analytics"}
        </Button>
        <Button size="sm" variant="danger-soft" onClick={onDelete}>
          Delete
        </Button>
      </div>

      {expanded && (
        <div className="mt-3 rounded-lg border border-slate-700/60 bg-slate-950/40 p-3">
          <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
            Scan Analytics
          </p>
          {loadingAnalytics ? (
            <p className="text-sm text-slate-500">Loading analytics...</p>
          ) : analytics?.length ? (
            <ul className="space-y-2">
              {analytics.map((event) => (
                <li
                  key={event.id}
                  className="rounded-lg border border-slate-800/80 bg-slate-950/50 px-3 py-2 text-xs"
                >
                  <div className="flex items-center justify-between gap-2 text-slate-300">
                    <span>{event.country ?? "Unknown"}</span>
                    <span className="text-slate-500">
                      {event.createdAt
                        ? new Date(event.createdAt).toLocaleString()
                        : "—"}
                    </span>
                  </div>
                  {event.ip && (
                    <p className="mt-1 font-mono text-slate-500">{event.ip}</p>
                  )}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-slate-500">No scan events yet</p>
          )}
        </div>
      )}
    </article>
  );
}
