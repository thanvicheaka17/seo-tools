import { useCallback, useEffect, useState } from "react";
import { getAllUrls, getHealth, getStats } from "~/lib/api";
import type { StatsResponse, UrlResponse } from "~/lib/types";
import { AppShell } from "~/components/app-shell";
import { CreateUrlForm } from "~/components/url/create-url-form";
import { CountryBreakdown, StatsCards } from "~/components/url/stats-cards";
import { UrlTable } from "~/components/url/url-table";
import { useToast } from "~/components/toast";
import { Alert } from "~/components/ui/alert";
import { PageHeader } from "~/components/ui/page-header";

export function UrlDashboard() {
  const { showToast } = useToast();
  const [summary, setSummary] = useState<StatsResponse | null>(null);
  const [urls, setUrls] = useState<UrlResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [storageWarning, setStorageWarning] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [statsResult, urlsResult] = await Promise.all([getStats(), getAllUrls()]);
      setSummary(statsResult);
      setUrls(urlsResult);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to load data");
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  useEffect(() => {
    getHealth()
      .then((health) => {
        if (!health.ready && health.message) {
          setStorageWarning(health.message);
        }
      })
      .catch(() => {
        // ignore health check errors
      });
  }, []);

  return (
    <AppShell
      title="Link Shortener"
      description="Short URLs with click tracking and geo stats"
    >
      <PageHeader
        title="Link Shortener"
        description="Create short URLs, track clicks, and view geographic breakdowns."
        loading={loading}
        onRefresh={() => void loadData()}
      />

      {storageWarning && <Alert tone="warning">{storageWarning}</Alert>}

      <StatsCards summary={summary} />
      <CreateUrlForm onCreated={loadData} />
      {loading && !urls.length ? (
        <div className="mb-6 py-12 text-center text-sm text-slate-500">Loading stats...</div>
      ) : (
        <UrlTable urls={urls} onChanged={loadData} />
      )}
      <CountryBreakdown summary={summary} />
    </AppShell>
  );
}
