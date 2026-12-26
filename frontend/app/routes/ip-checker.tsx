import { useEffect, useMemo, useRef, useState } from "react";
import type { Route } from "./+types/ip-checker";
import { AppShell } from "~/components/app-shell";
import { PageHeader } from "~/components/ui/page-header";
import { ProtectedRoute } from "~/components/protected-route";
import { ToolAccessRoute } from "~/components/subscription/tool-access-route";
import { checkIpLocations } from "~/lib/api";
import type { IpCheckResponse } from "~/lib/types";

declare global {
  interface Window {
    L?: any;
  }
}

export function meta({}: Route.MetaArgs) {
  return [
    { title: "IP Checker - SEO Toolkit" },
    { name: "description", content: "Check IP addresses and view their mapped geolocation." },
  ];
}

const SAMPLE_IPS = [""];

function parseInput(raw: string) {
  return raw
    .split(/[\n,]+/)
    .map((value) => value.trim())
    .filter(Boolean);
}

function getCountryFlag(countryCode?: string | null) {
  if (!countryCode) return "🏳️";

  const code = countryCode.toUpperCase();
  if (code.length !== 2) return "🏳️";

  return code
    .split("")
    .map((char) => String.fromCodePoint(char.charCodeAt(0) + 127397))
    .join("");
}

function IpResultCard({ item, index }: { item: NonNullable<IpCheckResponse["results"]>[number]; index: number }) {
  const mapRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!mapRef.current || item.latitude == null || item.longitude == null) return;

    const container = mapRef.current;
    const existing = (container as any).__leafletMap;
    if (existing) {
      existing.remove();
    }

    const init = async () => {
      if (!window.L) {
        const css = document.createElement("link");
        css.rel = "stylesheet";
        css.href = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css";
        document.head.appendChild(css);

        await new Promise<void>((resolve) => {
          const script = document.createElement("script");
          script.src = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js";
          script.onload = () => resolve();
          script.onerror = () => resolve();
          document.body.appendChild(script);
        });
      }

      if (!window.L || !container) return;

      const lat = Number(item.latitude);
      const lng = Number(item.longitude);
      const map = window.L.map(container, { zoomControl: true, scrollWheelZoom: true, inertia: true }).setView([lat, lng], 5);

      window.L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      }).addTo(map);

      window.L.marker([lat, lng]).addTo(map).bindPopup(`${item.ip}<br/>${item.city ?? item.region ?? item.country ?? "Unknown"}`);
      (container as any).__leafletMap = map;
    };

    void init();

    return () => {
      const map = (container as any).__leafletMap;
      if (map) {
        map.remove();
        delete (container as any).__leafletMap;
      }
    };
  }, [item]);

  return (
    <div className="rounded-2xl border border-border bg-surface-raised p-4 shadow-sm">
      <div className="mb-3 flex items-center justify-between gap-3">
        <h3 className="font-semibold text-foreground">{item.ip}</h3>
        <span
          className={`rounded-full px-2 py-1 text-[10px] font-semibold uppercase tracking-wide ${
            item.success === false || item.error
              ? "bg-red-100 text-red-700 dark:bg-red-500/10 dark:text-red-300"
              : "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-300"
          }`}
        >
          {item.success === false || item.error ? "Failed" : "OK"}
        </span>
      </div>

      <div className="mb-3 flex items-center gap-2 text-sm text-foreground">
        <span className="text-lg" aria-label={item.country ?? "Country flag"}>
          {getCountryFlag(item.country_code ?? null)}
        </span>
        <span>{item.country ?? "Unknown country"}</span>
      </div>

      {item.latitude != null && item.longitude != null ? (
        <div ref={mapRef} className="mb-3 h-70 w-full overflow-hidden rounded-xl border border-border" />
      ) : (
        <div className="mb-3 flex h-32 items-center justify-center rounded-xl border border-dashed border-border text-xs text-foreground-muted">
          No map data
        </div>
      )}

      {item.error ? (
        <p className="text-sm text-red-600 dark:text-red-300">{item.error}</p>
      ) : (
        <div className="space-y-2 text-sm text-foreground-muted">
          <p>Country: <span className="text-foreground">{item.country ?? "Unknown"}</span></p>
          <p>Region: <span className="text-foreground">{item.region ?? "Unknown"}</span></p>
          <p>City: <span className="text-foreground">{item.city ?? "Unknown"}</span></p>
          <p>ISP: <span className="text-foreground">{item.isp ?? item.org ?? "Unknown"}</span></p>
          <p>Coordinates: <span className="text-foreground">{item.latitude ?? "?"}, {item.longitude ?? "?"}</span></p>
        </div>
      )}
    </div>
  );
}

export default function IpCheckerPage() {
  const [input, setInput] = useState();
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<IpCheckResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const mapRef = useRef<HTMLDivElement | null>(null);

  const validLocations = useMemo(() => {
    if (!result) return [];
    return result.results.filter(
      (item) =>
        item.latitude != null &&
        item.longitude != null &&
        Number.isFinite(item.latitude) &&
        Number.isFinite(item.longitude),
    );
  }, [result]);

  useEffect(() => {
    if (!mapRef.current || !validLocations.length) return;

    const container = mapRef.current;
    const existingMap = (container as any).__leafletMap;
    if (existingMap) {
      existingMap.remove();
    }

    const loadMap = async () => {
      if (!window.L) {
        const css = document.createElement("link");
        css.rel = "stylesheet";
        css.href = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css";
        document.head.appendChild(css);

        await new Promise<void>((resolve) => {
          const script = document.createElement("script");
          script.src = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js";
          script.onload = () => resolve();
          script.onerror = () => resolve();
          document.body.appendChild(script);
        });
      }

      if (!window.L || !container) return;

      const bounds = window.L.latLngBounds(
        validLocations.map((item) => [Number(item.latitude), Number(item.longitude)]),
      );

      const map = window.L.map(container, { scrollWheelZoom: true }).fitBounds(bounds, {
        padding: [24, 24],
      });

      window.L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      }).addTo(map);

      validLocations.forEach((item) => {
        window.L.marker([Number(item.latitude), Number(item.longitude)])
          .addTo(map)
          .bindPopup(`${item.ip}<br/>${item.city ?? item.region ?? item.country ?? "Unknown"}`);
      });

      (container as any).__leafletMap = map;
    };

    void loadMap();

    return () => {
      const map = (container as any).__leafletMap;
      if (map) {
        map.remove();
        delete (container as any).__leafletMap;
      }
    };
  }, [validLocations]);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const ips = parseInput(input);

    if (!ips.length) {
      setError("Enter at least one IP address to check.");
      setResult(null);
      return;
    }

    setError(null);
    setLoading(true);

    try {
      const response = await checkIpLocations(ips);
      setResult(response);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to fetch IP data.");
      setResult(null);
    } finally {
      setLoading(false);
    }
  }

  return (
    <ProtectedRoute>
      <ToolAccessRoute toolId="ip-checker">
        <AppShell
          title="IP Checker"
          description="Check IP addresses and view their geolocation on a live map"
        >
          <PageHeader
            title="IP Checker"
            description="Lookup IP ownership, country, region, city, and geolocation data for one or more addresses."
          />

          <div className="mx-auto space-y-6 px-4 pb-20 pt-6 sm:px-6 lg:px-8">
            <form onSubmit={handleSubmit} className="rounded-2xl border border-border bg-surface-raised p-5 shadow-sm">
              <label className="mb-3 block text-sm font-medium text-foreground">IP addresses</label>
              <textarea
                value={input}
                onChange={(event) => setInput(event.target.value)}
                rows={8}
                className="w-full rounded-xl border border-border bg-bg px-3 py-3 text-sm text-foreground outline-none ring-0 transition focus:border-brand"
                placeholder="8.8.8.8\n1.1.1.1\n104.16.1.2"
              />

              <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
                <button
                  type="submit"
                  disabled={loading}
                  className="rounded-xl bg-brand px-4 py-2 text-sm font-medium text-brand-contrast transition hover:bg-brand-hover disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {loading ? "Checking..." : "Check IPs"}
                </button>

                <button
                  type="button"
                  onClick={() => setInput(SAMPLE_IPS.join("\n"))}
                  className="rounded-xl border border-border bg-surface px-3 py-2 text-sm text-foreground-muted transition hover:bg-surface-overlay"
                >
                  Load sample IPs
                </button>
              </div>

              {error && (
                <p className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300">
                  {error}
                </p>
              )}
            </form>

            {result && (
              <div className="space-y-5">
                <div className="rounded-2xl border border-border bg-surface-raised p-4 shadow-sm">
                  <p className="text-sm text-foreground-muted">Checked IPs</p>
                  <p className="mt-2 text-3xl font-semibold text-foreground">{result.count}</p>
                </div>

                <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                  {result.results.map((item, index) => (
                    <IpResultCard key={`${item.ip}-${index}`} item={item} index={index} />
                  ))}
                </div>
              </div>
            )}
          </div>
        </AppShell>
      </ToolAccessRoute>
    </ProtectedRoute>
  );
}
