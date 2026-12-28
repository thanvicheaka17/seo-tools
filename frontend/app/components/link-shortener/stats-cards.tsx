import type { ReactNode } from "react";
import type { LinkShortenerStatsResponse } from "~/lib/types";
import { Card, CardHeader } from "../ui/card";
import { Skeleton } from "../ui/skeleton";

interface StatsCardsProps {
  summary: LinkShortenerStatsResponse | null;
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

function IconLink({ className = "h-[18px] w-[18px]" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M13.19 8.688a4.5 4.5 0 0 1 1.242 7.244l-4.5 4.5a4.5 4.5 0 0 1-6.364-6.364l1.757-1.757m13.35-.622 1.757-1.757a4.5 4.5 0 0 0-6.364-6.364l-4.5 4.5a4.5 4.5 0 0 0 1.242 7.244"
      />
    </svg>
  );
}

function IconCursor({ className = "h-[18px] w-[18px]" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M15.042 21.672 13.684 16.6m0 0-2.51 2.225.569-9.47 5.227 7.917-3.286-.172ZM12 2.25V4.5m5.834.166-1.591 1.591M20.25 12H18m.166 5.834-1.591-1.591M4.5 12H2.25m5.834-5.834L6.493 4.575"
      />
    </svg>
  );
}

function IconPulse({ className = "h-[18px] w-[18px]" }: { className?: string }) {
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

function IconGlobe({ className = "h-[18px] w-[18px]" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z"
      />
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M3.6 9h16.8M3.6 15h16.8M12 3c2.4 3.2 2.4 8.8 0 12-2.4-3.2-2.4-8.8 0-12Z"
      />
    </svg>
  );
}

export function StatsCards({ summary, loading }: StatsCardsProps) {
  const topCountry = summary?.clicks_by_country[0];

  return (
    <section className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-2 md:grid-cols-3 2xl:grid-cols-4">
      <StatRowCard
        label="Total Links"
        value={summary?.total_links ?? "-"}
        icon={<IconLink />}
        loading={loading}
      />
      <StatRowCard
        label="Total Clicks"
        value={summary?.total_clicks ?? "-"}
        icon={<IconCursor />}
        loading={loading}
      />
      <StatRowCard
        label="Active Links"
        value={summary?.active_links ?? "-"}
        icon={<IconPulse />}
        loading={loading}
      />
      <StatRowCard
        label="Top Country"
        value={topCountry ? `${topCountry.country_code} (${topCountry.count})` : "-"}
        icon={<IconGlobe />}
        loading={loading}
      />
    </section>
  );
}

export function CountryBreakdown({ summary }: StatsCardsProps) {
  const countries = summary?.clicks_by_country ?? [];

  return (
    <Card>
      <CardHeader title="Clicks by Country" />
      <div className="flex flex-wrap gap-2">
        {countries.length ? (
          countries.map((country) => (
            <span
              key={country.country_code}
              className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface-overlay px-3 py-1.5 text-sm text-foreground-muted"
            >
              <span className="font-medium text-foreground-subtle">{country.country_code}</span>
              <span className="font-bold text-foreground">{country.count}</span>
            </span>
          ))
        ) : (
          <span className="text-sm text-foreground-muted">No click data yet</span>
        )}
      </div>
    </Card>
  );
}
