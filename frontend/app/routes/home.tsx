import type { Route } from "./+types/home";
import { ProtectedRoute } from "~/components/protected-route";
import { UrlDashboard } from "~/components/url/url-dashboard";

export function meta({}: Route.MetaArgs) {
  return [
    { title: "Link Shortener — SEO Toolkit" },
    { name: "description", content: "Create short URLs, track clicks, and view geo stats" },
  ];
}

export default function Home() {
  return (
    <ProtectedRoute>
      <UrlDashboard />
    </ProtectedRoute>
  );
}
