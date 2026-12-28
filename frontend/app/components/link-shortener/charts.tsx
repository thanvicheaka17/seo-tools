import type { Counts } from "~/lib/types";
import { Card } from "../ui/card";

export interface Column {
  key: string;
  /** Shown under the axis. */
  label: string;
  value: number;
  /** Shown on hover, focus and to screen readers. */
  detail: string;
}

/** Rounds the top of the axis up to 1, 2 or 5 times a power of ten (even, so half is whole). */
function axisMax(value: number): number {
  if (value <= 2) return 2;
  const power = 10 ** Math.floor(Math.log10(value));
  const step = [1, 2, 5, 10].find((n) => n * power >= value) ?? 10;
  return Math.max(4, step * power);
}

export function ColumnChart({
  title,
  columns,
  labelEvery,
}: {
  title: string;
  columns: Column[];
  labelEvery: number;
}) {
  const max = axisMax(Math.max(0, ...columns.map((column) => column.value)));

  return (
    <Card>
      <h2 className="mb-6 text-sm font-semibold text-foreground">{title}</h2>
      <div className="flex gap-2">
        <div className="flex h-40 flex-col justify-between text-right text-xs tabular-nums text-foreground-muted">
          {[max, max / 2, 0].map((tick) => (
            <span key={tick} className="-my-2">
              {tick.toLocaleString()}
            </span>
          ))}
        </div>
        <div className="min-w-0 flex-1">
          <div className="relative h-40">
            <div className="absolute inset-0 flex flex-col justify-between" aria-hidden>
              {[0, 1, 2].map((line) => (
                <div key={line} className="border-t border-border" />
              ))}
            </div>
            <ul className="absolute inset-0 flex">
              {columns.map((column, index) => (
                <li
                  key={column.key}
                  tabIndex={0}
                  aria-label={column.detail}
                  className="group relative flex h-full flex-1 items-end justify-center px-px outline-none hover:bg-surface-overlay/60 focus-visible:bg-surface-overlay"
                >
                  <div
                    className="w-full max-w-6 rounded-t bg-chart"
                    style={{ height: `${(column.value / max) * 100}%` }}
                  />
                  <span
                    className={`pointer-events-none absolute bottom-full z-10 mb-1 hidden whitespace-nowrap rounded-md border border-border bg-surface-raised px-2 py-1 text-xs text-foreground shadow-sm group-hover:block group-focus-visible:block ${
                      index < columns.length / 2 ? "left-0" : "right-0"
                    }`}
                  >
                    {column.detail}
                  </span>
                </li>
              ))}
            </ul>
          </div>
          <div className="mt-2 flex h-4 text-xs text-foreground-muted" aria-hidden>
            {columns.map((column, index) => (
              <span key={column.key} className="relative flex-1">
                {index % labelEvery === 0 && (
                  <span className="absolute left-0 whitespace-nowrap">{column.label}</span>
                )}
              </span>
            ))}
          </div>
        </div>
      </div>
    </Card>
  );
}

const BAR_LIST_LIMIT = 5;

/** The largest counts; the API sends them in descending order. */
export function BarList({
  title,
  counts,
  formatName = (name) => name,
}: {
  title: string;
  counts: Counts;
  formatName?: (name: string) => string;
}) {
  const all = Object.entries(counts);
  const entries = all.slice(0, BAR_LIST_LIMIT);
  const max = Math.max(1, ...entries.map(([, count]) => count));

  return (
    <Card padding="sm">
      <div className="mb-3 flex items-baseline justify-between gap-3">
        <h2 className="text-sm font-semibold text-foreground">{title}</h2>
        {all.length > entries.length && (
          <span className="text-xs text-foreground-muted">Top {BAR_LIST_LIMIT}</span>
        )}
      </div>
      {entries.length ? (
        <ul className="space-y-2.5">
          {entries.map(([name, count]) => (
            <li key={name}>
              <div className="mb-1 flex justify-between gap-3 text-sm">
                <span className="truncate text-foreground" title={formatName(name)}>
                  {formatName(name)}
                </span>
                <span className="tabular-nums text-foreground-muted">{count.toLocaleString()}</span>
              </div>
              <div
                className="h-1.5 rounded-r bg-chart"
                style={{ width: `${(count / max) * 100}%` }}
              />
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-foreground-muted">No data yet</p>
      )}
    </Card>
  );
}
