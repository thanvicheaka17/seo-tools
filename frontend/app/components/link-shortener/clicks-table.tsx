import type { LinkClicksResponse } from "~/lib/types";
import { Badge } from "../ui/badge";
import { Button } from "../ui/button";
import { Card } from "../ui/card";
import { EmptyState } from "../ui/empty-state";

const HEADINGS = ["Time", "IP address", "Location", "Device", "Browser", "Referrer", "Campaign"];

interface ClicksTableProps {
  clicks: LinkClicksResponse;
  offset: number;
  pageSize: number;
  loading: boolean;
  onPage: (offset: number) => void;
}

export function ClicksTable({ clicks, offset, pageSize, loading, onPage }: ClicksTableProps) {
  if (!clicks.total) return <EmptyState message="No clicks yet" />;

  return (
    <Card padding="none">
      <div className="overflow-x-auto">
        <table className="w-full whitespace-nowrap text-left text-sm">
          <thead>
            <tr className="border-b border-border text-xs text-foreground-muted">
              {HEADINGS.map((heading) => (
                <th key={heading} scope="col" className="px-4 py-3 font-medium">
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {clicks.items.map((click) => (
              <tr
                key={click.id}
                className="border-b border-border text-foreground last:border-0"
                title={click.user_agent ?? undefined}
              >
                <td className="px-4 py-2.5 tabular-nums">
                  {click.clicked_at ? new Date(click.clicked_at).toLocaleString() : "-"}
                </td>
                <td className="px-4 py-2.5 font-mono text-xs">{click.ip_address ?? "Not recorded"}</td>
                <td className="px-4 py-2.5">
                  {[click.city, click.region !== click.city && click.region, click.country_code]
                    .filter(Boolean)
                    .join(", ") || "Unknown"}
                </td>
                <td className="px-4 py-2.5">
                  <span className="capitalize">{click.device}</span> · {click.os}
                </td>
                <td className="px-4 py-2.5">
                  {click.browser} {click.is_bot && <Badge tone="amber">Bot</Badge>}
                </td>
                <td className="px-4 py-2.5">{click.referrer}</td>
                <td className="px-4 py-2.5">
                  {[click.utm_source, click.utm_medium, click.utm_campaign]
                    .filter(Boolean)
                    .join(" / ") || "-"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="flex items-center justify-between gap-3 border-t border-border px-4 py-3 text-sm text-foreground-muted">
        <span>
          {offset + 1}-{offset + clicks.items.length} of {clicks.total.toLocaleString()}
        </span>
        <div className="flex gap-2">
          <Button
            size="sm"
            disabled={loading || offset === 0}
            onClick={() => onPage(Math.max(0, offset - pageSize))}
          >
            Newer
          </Button>
          <Button
            size="sm"
            disabled={loading || offset + pageSize >= clicks.total}
            onClick={() => onPage(offset + pageSize)}
          >
            Older
          </Button>
        </div>
      </div>
    </Card>
  );
}
