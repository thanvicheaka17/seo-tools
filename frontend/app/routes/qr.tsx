import { useCallback, useEffect, useState } from "react";
import type { Route } from "./+types/qr";
import { getAllQrCodes } from "~/lib/api";
import type { QRResponse } from "~/lib/types";
import { ProtectedRoute } from "~/components/protected-route";
import { ToolAccessRoute } from "~/components/subscription/tool-access-route";
import { CreateQrModal } from "~/components/qr/form";
import { QrList } from "~/components/qr/list";
import { QrStatsCards } from "~/components/qr/stats-cards";
import { useToast } from "~/components/toast";
import { AppShell } from "~/components/app-shell";
import { Button } from "~/components/ui/button";
import { PageHeader } from "~/components/ui/page-header";
import { ToolIcon } from "~/components/ui/icons";
import { CardGridSkeleton } from "~/components/ui/skeleton";

export function meta({}: Route.MetaArgs) {
  return [
    { title: "QR Codes - SEO Toolkit" },
    { name: "description", content: "Generate and manage QR codes with analytics" },
  ];
}

export default function QrPage() {
  const { showToast } = useToast();
  const [qrCodes, setQrCodes] = useState<QRResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [createOpen, setCreateOpen] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getAllQrCodes();
      setQrCodes(data);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to load QR codes");
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  return (
    <ProtectedRoute>
      <ToolAccessRoute toolId="qr">
        <AppShell
          title="QR Codes"
          description="Generate branded QR codes with analytics"
        >
          <PageHeader
            title="QR Code Generator"
            description="Create custom QR codes with colors, logos, and download tracking."
            loading={loading}
            onRefresh={() => void loadData()}
            actions={
              <Button variant="primary" size="md" onClick={() => setCreateOpen(true)}>
                <ToolIcon name="qr" className="h-4 w-4" />
                Create QR code
              </Button>
            }
          />

          <CreateQrModal
            open={createOpen}
            onClose={() => setCreateOpen(false)}
            onCreated={loadData}
          />

          <QrStatsCards qrCodes={qrCodes} loading={loading && !qrCodes.length} />
          {loading && !qrCodes.length ? (
            <CardGridSkeleton label="Loading QR codes" withImage />
          ) : (
            <QrList qrCodes={qrCodes} onChanged={loadData} />
          )}
        </AppShell>
      </ToolAccessRoute>
    </ProtectedRoute>
  );
}
