import { useCallback, useEffect, useState } from "react";
import { getAllUrls, getHealth, getStats } from "~/lib/api";
import type { StatsResponse, UrlResponse } from "~/lib/types";
import { AppShell } from "~/components/app-shell";
import { CreateUrlForm } from "~/components/url/create-url-form";
import { CountryBreakdown, StatsCards } from "~/components/url/stats-cards";
import { UrlTable } from "~/components/url/url-table";
import { useToast } from "~/components/toast";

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
    <AppShell>
      {storageWarning && (
        <div className="mb-6 rounded-xl border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm text-amber-200">
          {storageWarning}
        </div>
      )}

      <div className="mb-6 flex justify-end">
        <button
          type="button"
          onClick={() => void loadData()}
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-800/60 px-4 py-2 text-sm font-medium text-slate-200 transition hover:border-slate-600 hover:bg-slate-800 disabled:opacity-60"
        >
          {loading ? "Refreshing..." : "Refresh"}
        </button>
      </div>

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
