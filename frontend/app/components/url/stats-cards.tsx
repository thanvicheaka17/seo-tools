import type { StatsResponse } from "~/lib/types";

interface StatsCardsProps {
  summary: StatsResponse | null;
}

export function StatsCards({ summary }: StatsCardsProps) {
  const topCountry = summary?.clicks_by_country[0];

  return (
    <section className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <StatCard label="Total Links" value={summary?.total_links ?? "—"} />
      <StatCard label="Total Clicks" value={summary?.total_clicks ?? "—"} />
      <StatCard label="Active Links" value={summary?.active_links ?? "—"} />
      <StatCard
        label="Top Country"
        value={topCountry ? `${topCountry.country_code} (${topCountry.count})` : "—"}
      />
    </section>
  );
}

function StatCard({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 shadow-sm backdrop-blur">
      <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">{label}</span>
      <p className="mt-3 text-3xl font-bold text-white">{value}</p>
    </div>
  );
}

export function CountryBreakdown({ summary }: StatsCardsProps) {
  const countries = summary?.clicks_by_country ?? [];

  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 shadow-sm backdrop-blur sm:p-6">
      <h2 className="mb-4 text-base font-semibold text-white">Clicks by Country</h2>
      <div className="flex flex-wrap gap-2">
        {countries.length ? (
          countries.map((country) => (
            <span
              key={country.country_code}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-sm text-slate-300"
            >
              <span className="font-medium text-slate-400">{country.country_code}</span>
              <span className="font-bold text-white">{country.count}</span>
            </span>
          ))
        ) : (
          <span className="text-sm text-slate-500">No click data yet</span>
        )}
      </div>
    </section>
  );
}
