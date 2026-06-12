import type { Route } from "./+types/home";
import { UrlDashboard } from "~/components/url/url-dashboard";

export function meta({}: Route.MetaArgs) {
  return [
    { title: "UrlShortener Dashboard" },
    { name: "description", content: "Monitor links, clicks, and geo stats" },
  ];
}

export default function Home() {
  return <UrlDashboard />;
}
