import { useCallback, useEffect, useState } from "react";
import { getAllQrCodes } from "~/lib/api";
import type { QRResponse } from "~/lib/types";
import { AppShell } from "~/components/app-shell";
import { CreateQrForm } from "~/components/qr/create-qr-form";
import { QrList } from "~/components/qr/qr-list";
import { useToast } from "~/components/toast";
import { PageHeader } from "~/components/ui/page-header";

export function QrDashboard() {
  const { showToast } = useToast();
  const [qrCodes, setQrCodes] = useState<QRResponse[]>([]);
  const [loading, setLoading] = useState(true);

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
    <AppShell
      title="QR Codes"
      description="Generate branded QR codes with analytics"
    >
      <PageHeader
        title="QR Code Generator"
        description="Create custom QR codes with colors, logos, and download tracking."
        loading={loading}
        onRefresh={() => void loadData()}
      />

      <CreateQrForm onCreated={loadData} />
      {loading && !qrCodes.length ? (
        <div className="py-12 text-center text-sm text-slate-500">Loading QR codes...</div>
      ) : (
        <QrList qrCodes={qrCodes} onChanged={loadData} />
      )}
    </AppShell>
  );
}
