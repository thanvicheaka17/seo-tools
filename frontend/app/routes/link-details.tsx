import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router";
import type { Route } from "./+types/link-details";
import { getLinkClicks, getLinkDetails } from "~/lib/api";
import type { LinkClicksResponse, LinkDetailsResponse } from "~/lib/types";
import { AppShell } from "~/components/app-shell";
import { BarList, ColumnChart } from "~/components/link-shortener/charts";
import { ClicksTable } from "~/components/link-shortener/clicks-table";
import { WorldMap } from "~/components/link-shortener/world-map";
import { ProtectedRoute } from "~/components/protected-route";
import { ToolAccessRoute } from "~/components/subscription/tool-access-route";
import { useToast } from "~/components/toast";
import { Alert } from "~/components/ui/alert";
import { Button } from "~/components/ui/button";
import { StatCard } from "~/components/ui/card";
import { PageHeader } from "~/components/ui/page-header";
import { LinkDetailsSkeleton } from "~/components/ui/skeleton";

const PAGE_SIZE = 25;

export function meta({ params }: Route.MetaArgs) {
  return [{ title: `/${params.code} - Link Shortener - SEO Toolkit` }];
}

export default function LinkDetailsPage({ params }: Route.ComponentProps) {
  return (
    <ProtectedRoute>
      <ToolAccessRoute toolId="links">
        <AppShell>
          <Link
            to="/link-shortener"
            className="mb-4 inline-block text-sm text-foreground-muted hover:text-foreground"
          >
            ← All links
          </Link>
          <LinkDetails key={params.code} code={params.code} />
        </AppShell>
      </ToolAccessRoute>
    </ProtectedRoute>
  );
}

function LinkDetails({ code }: { code: string }) {
  const { showToast } = useToast();
  const [details, setDetails] = useState<LinkDetailsResponse | null>(null);
  const [clicks, setClicks] = useState<LinkClicksResponse | null>(null);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [detailsResult, clicksResult] = await Promise.all([
        getLinkDetails(code),
        getLinkClicks(code, PAGE_SIZE, 0),
      ]);
      setDetails(detailsResult);
      setClicks(clicksResult);
      setOffset(0);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load link details");
    } finally {
      setLoading(false);
    }
  }, [code]);

  useEffect(() => {
    void load();
  }, [load]);

  async function showPage(nextOffset: number) {
    setLoading(true);
    try {
      setClicks(await getLinkClicks(code, PAGE_SIZE, nextOffset));
      setOffset(nextOffset);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to load clicks", "error");
    } finally {
      setLoading(false);
    }
  }

  function copyLink(url: string) {
    void navigator.clipboard.writeText(url).then(() => showToast("Copied to clipboard", "success"));
  }

  if (error) return <Alert tone="error">{error}</Alert>;
  if (!details || !clicks) return <LinkDetailsSkeleton />;

  const { stats } = details;

  return (
    <div className="space-y-6">
      <PageHeader
        title={`/${details.code}`}
        actions={
          <>
            <Button onClick={() => copyLink(details.short_url)}>Copy link</Button>
            <Button disabled={loading} onClick={() => void load()}>
              Refresh
            </Button>
          </>
        }
      />

      <dl className="grid gap-x-8 gap-y-3 text-sm sm:grid-cols-2">
        <Info label="Short URL" value={details.short_url} href={details.short_url} />
        <Info label="Destination" value={details.destination_url} href={details.destination_url} />
        <Info label="Created" value={formatTime(details.created_at)} />
        <Info
          label="First and last click"
          value={
            stats.first_clicked_at
              ? `${formatTime(stats.first_clicked_at)} - ${formatTime(stats.last_clicked_at)}`
              : "No clicks yet"
          }
        />
      </dl>

      <section className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-5">
        <StatCard label="Total clicks" value={stats.total_clicks.toLocaleString()} />
        <StatCard label="Unique visitors" value={stats.unique_clicks.toLocaleString()} />
        <StatCard label="Human" value={stats.human_clicks.toLocaleString()} />
        <StatCard label="Bots" value={stats.bot_clicks.toLocaleString()} />
        <StatCard label="QR scans" value={stats.qr_scans.toLocaleString()} />
      </section>

      <section className="grid gap-4 lg:grid-cols-2">
        <ColumnChart
          title={`Clicks per day, last ${stats.clicks_by_date.length} days (UTC)`}
          labelEvery={7}
          columns={stats.clicks_by_date.map((day) => ({
            key: day.date,
            label: formatDay(day.date),
            value: day.total,
            detail: `${formatDay(day.date)}: ${day.total} clicks, ${day.unique} unique`,
          }))}
        />
        <ColumnChart
          title={`Clicks by hour of day, all time (${stats.timezone.replaceAll("_", " ")})`}
          labelEvery={6}
          columns={Object.entries(stats.clicks_by_hour_local)
            .sort(([a], [b]) => Number(a) - Number(b))
            .map(([hour, count]) => ({
              key: hour,
              label: `${hour}:00`,
              value: count,
              detail: `${hour}:00: ${count} clicks`,
            }))}
        />
      </section>

      <WorldMap
        title="Clicks by country"
        counts={stats.clicks_by_country}
        formatName={countryName}
      />

      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <BarList title="Countries" counts={stats.top_countries} formatName={countryName} />
        <BarList title="Cities" counts={stats.top_cities} />
        <BarList title="Referrers" counts={stats.referrers} />
        <BarList title="Devices" counts={stats.devices} formatName={capitalize} />
        <BarList title="Operating systems" counts={stats.os} />
        <BarList title="Browsers" counts={stats.browsers} />
        <BarList title="UTM sources" counts={stats.utm_breakdown.sources} />
        <BarList title="UTM mediums" counts={stats.utm_breakdown.mediums} />
        <BarList title="UTM campaigns" counts={stats.utm_breakdown.campaigns} />
      </section>

      <section>
        <h2 className="mb-3 text-base font-semibold text-foreground">Click log</h2>
        <ClicksTable
          clicks={clicks}
          offset={offset}
          pageSize={PAGE_SIZE}
          loading={loading}
          onPage={(nextOffset) => void showPage(nextOffset)}
        />
      </section>
    </div>
  );
}

function Info({ label, value, href }: { label: string; value: string; href?: string }) {
  // Destinations are typed in by users, so only web addresses become links.
  const isWebUrl = href && /^https?:\/\//i.test(href);

  return (
    <div className="min-w-0">
      <dt className="text-foreground-muted">{label}</dt>
      <dd className="mt-0.5 truncate text-foreground" title={value}>
        {isWebUrl ? (
          <a
            href={href}
            target="_blank"
            rel="noopener noreferrer"
            className="underline underline-offset-2 text-blue-600 hover:text-blue-800 dark:text-blue-400 dark:hover:text-blue-300"
          >
            {value}
          </a>
        ) : (
          value
        )}
      </dd>
    </div>
  );
}

function formatTime(value: string | null) {
  return value ? new Date(value).toLocaleString() : "-";
}

function formatDay(date: string) {
  return new Date(`${date}T00:00:00Z`).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
}

function capitalize(value: string) {
  return value.charAt(0).toUpperCase() + value.slice(1);
}

function countryName(code: string) {
  if (code === "OTHER") return "Other";
  if (!/^[A-Z]{2}$/.test(code)) return code;
  return new Intl.DisplayNames(undefined, { type: "region" }).of(code) ?? code;
}
