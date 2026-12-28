import type { ReactNode } from "react";
import type { QRResponse } from "~/lib/types";
import { Card } from "../ui/card";
import { Skeleton } from "../ui/skeleton";

interface QrStatsCardsProps {
  qrCodes: QRResponse[];
  loading?: boolean;
}

function StatRowCard({
  label,
  value,
  icon,
  loading,
}: {
  label: string;
  value: string | number;
  icon: ReactNode;
  loading?: boolean;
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
        {loading ? (
          <Skeleton className="h-8 w-12" />
        ) : (
          <p className="truncate text-2xl font-semibold tabular-nums tracking-tight text-foreground">
            {value}
          </p>
        )}
      </div>
    </Card>
  );
}

function IconQr({ className = "h-[18px] w-[18px]" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M3.75 4.875c0-.621.504-1.125 1.125-1.125h4.5c.621 0 1.125.504 1.125 1.125v4.5c0 .621-.504 1.125-1.125 1.125h-4.5A1.125 1.125 0 0 1 3.75 9.375v-4.5ZM3.75 14.625c0-.621.504-1.125 1.125-1.125h4.5c.621 0 1.125.504 1.125 1.125v4.5c0 .621-.504 1.125-1.125 1.125h-4.5a1.125 1.125 0 0 1-1.125-1.125v-4.5ZM13.5 4.875c0-.621.504-1.125 1.125-1.125h4.5c.621 0 1.125.504 1.125 1.125v4.5c0 .621-.504 1.125-1.125 1.125h-4.5A1.125 1.125 0 0 1 13.5 9.375v-4.5Z"
      />
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M6.75 6.75h.75v.75h-.75v-.75ZM6.75 16.5h.75v.75h-.75v-.75ZM16.5 6.75h.75v.75h-.75v-.75ZM13.5 13.5h.75v.75h-.75v-.75ZM13.5 19.5h.75v.75h-.75v-.75ZM19.5 13.5h.75v.75h-.75v-.75ZM19.5 19.5h.75v.75h-.75v-.75ZM16.5 16.5h.75v.75h-.75v-.75Z"
      />
    </svg>
  );
}

function IconDownload({ className = "h-[18px] w-[18px]" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M3 16.5v2.25A2.25 2.25 0 0 0 5.25 21h13.5A2.25 2.25 0 0 0 21 18.75V16.5M7.5 12 12 16.5m0 0 4.5-4.5M12 16.5V3"
      />
    </svg>
  );
}

function IconAvg({ className = "h-[18px] w-[18px]" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M10.5 6a7.5 7.5 0 1 0 7.5 7.5h-7.5V6Z"
      />
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M13.5 10.5H21A7.5 7.5 0 0 0 13.5 3v7.5Z"
      />
    </svg>
  );
}

function IconTrophy({ className = "h-[18px] w-[18px]" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M16.5 18.75h-9m9 0a3 3 0 0 1 3 3h-15a3 3 0 0 1 3-3m9 0v-4.5A3.75 3.75 0 0 0 12 10.5m0 0A3.75 3.75 0 0 0 8.25 14.25v4.5m3.75-8.25V3m0 0L9 6m3-3 3 3"
      />
    </svg>
  );
}

export function QrStatsCards({ qrCodes, loading }: QrStatsCardsProps) {
  const totalDownloads = qrCodes.reduce((sum, qr) => sum + qr.downloads, 0);
  const topQr = qrCodes.reduce<QRResponse | null>(
    (best, qr) => (!best || qr.downloads > best.downloads ? qr : best),
    null,
  );

  return (
    <section className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-2 md:grid-cols-3 2xl:grid-cols-4">
      <StatRowCard
        label="Total QR Codes"
        value={qrCodes.length || "-"}
        icon={<IconQr />}
        loading={loading}
      />
      <StatRowCard
        label="Total Downloads"
        value={qrCodes.length ? totalDownloads : "-"}
        icon={<IconDownload />}
        loading={loading}
      />
      <StatRowCard
        label="Avg. Downloads"
        value={qrCodes.length ? (totalDownloads / qrCodes.length).toFixed(1) : "-"}
        icon={<IconAvg />}
        loading={loading}
      />
      <StatRowCard
        label="Most Downloaded"
        value={topQr && topQr.downloads > 0 ? `#${topQr.id} (${topQr.downloads})` : "-"}
        icon={<IconTrophy />}
        loading={loading}
      />
    </section>
  );
}
