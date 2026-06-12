import { useMemo, useState } from "react";
import { deleteUrl, updateUrl } from "~/lib/api";
import type { UrlResponse } from "~/lib/types";
import { useToast } from "../toast";
import { Badge } from "../ui/badge";
import { Button } from "../ui/button";
import { CardHeader } from "../ui/card";
import { EmptyState } from "../ui/empty-state";
import { Input } from "../ui/input";

interface UrlTableProps {
  urls: UrlResponse[];
  onChanged: () => Promise<void>;
}

export function UrlTable({ urls, onChanged }: UrlTableProps) {
  const { showToast } = useToast();
  const [search, setSearch] = useState("");
  const [expanded, setExpanded] = useState<string | null>(null);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return urls;
    return urls.filter(
      (item) =>
        item.short_code.toLowerCase().includes(q) ||
        item.original_url.toLowerCase().includes(q),
    );
  }, [search, urls]);

  async function handleToggleActive(code: string, isActive: boolean) {
    try {
      await updateUrl(code, { isActive });
      showToast(isActive ? "Link enabled" : "Link disabled");
      await onChanged();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Update failed");
    }
  }

  async function handleDelete(code: string) {
    if (!window.confirm(`Delete link /${code}?`)) return;
    try {
      await deleteUrl(code);
      showToast("Deleted");
      await onChanged();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Delete failed");
    }
  }

  function copyLink(url: string) {
    void navigator.clipboard.writeText(url).then(() => showToast("Copied!"));
  }

  return (
    <section className="mb-6">
      <CardHeader
        action={
          <div className="flex gap-2">
            <Input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Filter..."
              className="min-w-[160px] py-2 sm:min-w-[200px]"
            />
            <Button size="sm" onClick={() => setSearch("")}>
              Clear
            </Button>
          </div>
        }
      />

      {!filtered.length ? (
        <EmptyState message="No links found" />
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {filtered.map((item) => (
            <UrlCard
              key={item.id}
              item={item}
              expanded={expanded === item.short_code}
              onToggleDetails={() =>
                setExpanded((current) =>
                  current === item.short_code ? null : item.short_code,
                )
              }
              onCopy={() => copyLink(item.short_url)}
              onToggleActive={(isActive) => handleToggleActive(item.short_code, isActive)}
              onDelete={() => handleDelete(item.short_code)}
            />
          ))}
        </div>
      )}
    </section>
  );
}

function UrlCard({
  item,
  expanded,
  onToggleDetails,
  onCopy,
  onToggleActive,
  onDelete,
}: {
  item: UrlResponse;
  expanded: boolean;
  onToggleDetails: () => void;
  onCopy: () => void;
  onToggleActive: (isActive: boolean) => void;
  onDelete: () => void;
}) {
  return (
    <article className="flex flex-col rounded-xl border border-slate-800/80 bg-slate-900/70 p-4 shadow-sm transition hover:border-slate-700/80">
      <div className="mb-3 flex items-start justify-between gap-2">
        <StatusBadge item={item} />
        <span className="shrink-0 rounded-lg bg-slate-800/80 px-2.5 py-1 text-xs font-bold text-white">
          {item.clicks} {item.clicks === 1 ? "click" : "clicks"}
        </span>
      </div>

      <a
        href={item.short_url}
        target="_blank"
        rel="noreferrer"
        className="mb-2 font-mono text-sm font-semibold text-indigo-400 hover:text-indigo-300"
      >
        /{item.short_code}
      </a>

      <p className="mb-4 line-clamp-2 text-sm text-slate-400" title={item.original_url}>
        {item.original_url}
      </p>

      <dl className="mb-4 grid grid-cols-2 gap-2 text-xs">
        <InfoCell label="Expires" value={item.expiresAt ? fmtDate(item.expiresAt) : "Never"} />
        <InfoCell label="Created" value={fmtDate(item.createdAt)} />
      </dl>

      <div className="mt-auto flex flex-wrap gap-1.5 border-t border-slate-800/80 pt-3">
        <Button size="sm" onClick={onCopy}>Copy</Button>
        <Button size="sm" onClick={onToggleDetails}>
          {expanded ? "Hide" : "Details"}
        </Button>
        <Button size="sm" onClick={() => onToggleActive(!item.isActive)}>
          {item.isActive ? "Disable" : "Enable"}
        </Button>
        <Button size="sm" variant="danger-soft" onClick={onDelete}>
          Delete
        </Button>
      </div>

      {expanded && (
        <div className="mt-3 rounded-lg border border-slate-700/60 bg-slate-950/40 p-3">
          <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
            Link Info
          </p>
          <div className="grid gap-2 sm:grid-cols-2">
            <InfoCell label="Short URL" value={item.short_url} />
            <InfoCell label="Updated" value={fmtDate(item.updatedAt)} />
          </div>
        </div>
      )}
    </article>
  );
}

function StatusBadge({ item }: { item: UrlResponse }) {
  if (!item.isActive) return <Badge tone="red">Inactive</Badge>;
  if (item.expiresAt && new Date(item.expiresAt) <= new Date()) {
    return <Badge tone="amber">Expired</Badge>;
  }
  return <Badge tone="green">Active</Badge>;
}

function InfoCell({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-slate-800/80 bg-slate-950/50 px-3 py-2">
      <p className="text-xs uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-1 truncate text-sm text-slate-200" title={value}>
        {value}
      </p>
    </div>
  );
}

function fmtDate(val: string | null) {
  if (!val) return "—";
  return new Date(val).toLocaleString();
}
