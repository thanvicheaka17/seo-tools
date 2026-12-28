import { useCallback, useEffect, useState } from "react";
import type { Route } from "./+types/link-shortener";
import { getAllShortLinks, getHealth, getShortLinkStats } from "~/lib/api";
import type { LinkShortenerStatsResponse, ShortLinkResponse } from "~/lib/types";
import { ProtectedRoute } from "~/components/protected-route";
import { ToolAccessRoute } from "~/components/subscription/tool-access-route";
import { CreateLinkModal } from "~/components/link-shortener/form";
import { StatsCards } from "~/components/link-shortener/stats-cards";
import { LinkShortenerTable } from "~/components/link-shortener/table";
import { useToast } from "~/components/toast";
import { Alert } from "~/components/ui/alert";
import { AppShell } from "~/components/app-shell";
import { Button } from "~/components/ui/button";
import { PageHeader } from "~/components/ui/page-header";
import { ToolIcon } from "~/components/ui/icons";
import { CardGridSkeleton } from "~/components/ui/skeleton";

export function meta({}: Route.MetaArgs) {
  return [
    { title: "Link Shortener - SEO Toolkit" },
    { name: "description", content: "Create short URLs, track clicks, and view geo stats" },
  ];
}

export default function LinkShortenerPage() {
  const { showToast } = useToast();
  const [summary, setSummary] = useState<LinkShortenerStatsResponse | null>(null);
  const [links, setLinks] = useState<ShortLinkResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [storageWarning, setStorageWarning] = useState<string | null>(null);
  const [createOpen, setCreateOpen] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [statsResult, linksResult] = await Promise.all([getShortLinkStats(), getAllShortLinks()]);
      setSummary(statsResult);
      setLinks(linksResult);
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
    <ProtectedRoute>
      <ToolAccessRoute toolId="links">
        <AppShell
          title="Link Shortener"
          description="Short URLs with click tracking and geo stats"
        >
          <PageHeader
            title="Link Shortener"
            description="Create short URLs, track clicks, and view geographic breakdowns."
            loading={loading}
            onRefresh={() => void loadData()}
            actions={
              <Button variant="primary" size="md" onClick={() => setCreateOpen(true)}>
                <ToolIcon name="link" className="h-4 w-4" />
                Create short link
              </Button>
            }
          />

          <CreateLinkModal
            open={createOpen}
            onClose={() => setCreateOpen(false)}
            onCreated={loadData}
          />

          {storageWarning && (
            <Alert tone="warning" className="mb-6">
              {storageWarning}
            </Alert>
          )}

          <StatsCards summary={summary} loading={loading && !summary} />
          {loading && !links.length ? (
            <CardGridSkeleton label="Loading short links" />
          ) : (
            <LinkShortenerTable links={links} onChanged={loadData} />
          )}
        </AppShell>
      </ToolAccessRoute>
    </ProtectedRoute>
  );
}
