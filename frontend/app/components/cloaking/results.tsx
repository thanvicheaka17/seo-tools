import type { CloakingScanResponse } from "~/lib/types";
import { Badge } from "../ui/badge";
import { Card, CardHeader, StatCard } from "../ui/card";
import { EmptyState } from "../ui/empty-state";

interface CloakingResultsProps {
  result: CloakingScanResponse | null;
}

function riskTone(risk: string): "green" | "amber" | "red" {
  if (risk === "HIGH") return "red";
  if (risk === "MEDIUM") return "amber";
  return "green";
}

function statusTone(status: string): "green" | "amber" | "red" | "indigo" | "slate" {
  if (status === "CLOAKING") return "red";
  if (status === "SUSPICIOUS") return "amber";
  if (status === "DYNAMIC") return "indigo";
  if (status === "CLEAN") return "green";
  return "slate";
}

export function CloakingResults({ result }: CloakingResultsProps) {
  if (!result) {
    return <EmptyState message="Run a scan to see cloaking analysis here." />;
  }

  const cloakingHits = result.results.filter((r) => r.status === "CLOAKING").length;
  const suspiciousHits = result.results.filter((r) => r.status === "SUSPICIOUS").length;

  return (
    <section className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Risk level" value={result.summary.risk} />
        <StatCard label="Confidence" value={`${result.summary.confidence}%`} />
        <StatCard label="Cloaking hits" value={cloakingHits} />
        <StatCard label="Suspicious" value={suspiciousHits} />
      </div>

      <Card>
        <CardHeader title="Summary" />
        <div className="flex flex-wrap items-center gap-3">
          <p className="text-lg font-semibold text-foreground">{result.summary.status}</p>
          <Badge tone={riskTone(result.summary.risk)}>{result.summary.risk} risk</Badge>
        </div>
        <p className="mt-2 break-all text-sm text-foreground-muted">{result.url}</p>
      </Card>

      <Card>
        <CardHeader
          title="Test results"
          description={`${result.results.length} profile comparison${result.results.length === 1 ? "" : "s"}`}
        />
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead>
              <tr className="border-b border-border text-xs font-semibold uppercase tracking-wide text-foreground-subtle">
                <th className="px-3 py-2">Test profile</th>
                <th className="px-3 py-2">Similarity</th>
                <th className="px-3 py-2">Status</th>
                <th className="px-3 py-2">Reason</th>
              </tr>
            </thead>
            <tbody>
              {result.results.map((row) => (
                <tr key={row.test} className="border-b border-border/60 last:border-0">
                  <td className="px-3 py-3 font-mono text-xs text-foreground">{row.test}</td>
                  <td className="px-3 py-3 text-foreground-muted">{row.similarity}%</td>
                  <td className="px-3 py-3">
                    <Badge tone={statusTone(row.status)}>{row.status}</Badge>
                  </td>
                  <td className="px-3 py-3 text-foreground-muted">{row.reason || "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card padding="sm">
        <CardHeader title="Scan configuration" />
        <dl className="grid gap-4 px-4 pb-4 sm:grid-cols-3">
          <div>
            <dt className="text-xs font-semibold uppercase tracking-wide text-foreground-subtle">
              User agents
            </dt>
            <dd className="mt-1 text-sm text-foreground">
              {result.config.userAgent.join(", ")}
            </dd>
          </div>
          <div>
            <dt className="text-xs font-semibold uppercase tracking-wide text-foreground-subtle">
              Referrers
            </dt>
            <dd className="mt-1 text-sm text-foreground">
              {result.config.referrer.join(", ")}
            </dd>
          </div>
          <div>
            <dt className="text-xs font-semibold uppercase tracking-wide text-foreground-subtle">
              JavaScript
            </dt>
            <dd className="mt-1 text-sm text-foreground">{result.config.js.join(", ")}</dd>
          </div>
        </dl>
      </Card>
    </section>
  );
}
