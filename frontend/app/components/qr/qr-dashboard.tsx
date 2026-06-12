import { useCallback, useEffect, useState } from "react";
import { getAllQrCodes } from "~/lib/api";
import type { QRResponse } from "~/lib/types";
import { AppShell } from "~/components/app-shell";
import { CreateQrForm } from "~/components/qr/create-qr-form";
import { QrList } from "~/components/qr/qr-list";
import { useToast } from "~/components/toast";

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
    <AppShell>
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

      <CreateQrForm onCreated={loadData} />
      {loading && !qrCodes.length ? (
        <div className="py-12 text-center text-sm text-slate-500">Loading QR codes...</div>
      ) : (
        <QrList qrCodes={qrCodes} onChanged={loadData} />
      )}
    </AppShell>
  );
}
