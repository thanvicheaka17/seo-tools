import type { Route } from "./+types/qr";
import { ProtectedRoute } from "~/components/protected-route";
import { ToolAccessRoute } from "~/components/subscription/tool-access-route";
import { QrDashboard } from "~/components/qr/qr-dashboard";

export function meta({}: Route.MetaArgs) {
  return [
    { title: "QR Codes — SEO Toolkit" },
    { name: "description", content: "Generate and manage QR codes with analytics" },
  ];
}

export default function QrPage() {
  return (
    <ProtectedRoute>
      <ToolAccessRoute toolId="qr">
        <QrDashboard />
      </ToolAccessRoute>
    </ProtectedRoute>
  );
}
