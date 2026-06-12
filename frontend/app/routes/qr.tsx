import type { Route } from "./+types/qr";
import { QrDashboard } from "~/components/qr/qr-dashboard";

export function meta({}: Route.MetaArgs) {
  return [
    { title: "QR Generator — UrlShortener" },
    { name: "description", content: "Generate and manage QR codes" },
  ];
}

export default function QrPage() {
  return <QrDashboard />;
}
