import { useMemo, useState } from "react";
import { deleteUrl, updateUrl } from "~/lib/api";
import type { UrlResponse } from "~/lib/types";
import { useToast } from "../toast";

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
      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <h2 className="text-base font-semibold text-white">Your Links</h2>
        <div className="flex gap-2">
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter by short code..."
            className="min-w-0 flex-1 rounded-lg border border-slate-700 bg-slate-800/80 px-3.5 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 sm:min-w-[240px]"
          />
          <button
            type="button"
            onClick={() => setSearch("")}
            className="rounded-lg border border-slate-700 bg-slate-800/60 px-3 py-2 text-xs font-medium text-slate-300 transition hover:bg-slate-800"
          >
            Clear
          </button>
        </div>
      </div>

      {!filtered.length ? (
        <div className="py-12 text-center text-sm text-slate-500">No links found</div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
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
    <article className="flex flex-col rounded-xl border border-slate-800 bg-slate-900/70 p-4 shadow-sm transition hover:border-slate-700 hover:bg-slate-900/60">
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
        <div className="rounded-lg border border-slate-800 bg-slate-900/60 px-2.5 py-2">
          <dt className="text-slate-500">Expires</dt>
          <dd className="mt-0.5 font-medium text-slate-200">
            {item.expiresAt ? fmtDate(item.expiresAt) : "Never"}
          </dd>
        </div>
        <div className="rounded-lg border border-slate-800 bg-slate-900/60 px-2.5 py-2">
          <dt className="text-slate-500">Created</dt>
          <dd className="mt-0.5 font-medium text-slate-200">{fmtDate(item.createdAt)}</dd>
        </div>
      </dl>

      <div className="mt-auto flex flex-wrap gap-1.5 border-t border-slate-800 pt-3">
        <ActionButton onClick={onCopy}>Copy</ActionButton>
        <ActionButton onClick={onToggleDetails}>
          {expanded ? "Hide" : "Details"}
        </ActionButton>
        <ActionButton onClick={() => onToggleActive(!item.isActive)}>
          {item.isActive ? "Disable" : "Enable"}
        </ActionButton>
        <ActionButton danger onClick={onDelete}>
          Delete
        </ActionButton>
      </div>

      {expanded && (
        <div className="mt-3 rounded-lg border border-slate-700/80 bg-slate-900/60 p-3">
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
  if (!item.isActive) {
    return <Badge tone="red">Inactive</Badge>;
  }
  if (item.expiresAt && new Date(item.expiresAt) <= new Date()) {
    return <Badge tone="amber">Expired</Badge>;
  }
  return <Badge tone="green">Active</Badge>;
}

function Badge({
  children,
  tone,
}: {
  children: React.ReactNode;
  tone: "green" | "amber" | "red";
}) {
  const colors = {
    green: "bg-emerald-500/15 text-emerald-400",
    amber: "bg-amber-500/15 text-amber-400",
    red: "bg-red-500/15 text-red-400",
  };
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${colors[tone]}`}
    >
      {children}
    </span>
  );
}

function ActionButton({
  children,
  onClick,
  danger = false,
}: {
  children: React.ReactNode;
  onClick: () => void;
  danger?: boolean;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={
        danger
          ? "rounded-md border border-red-500/30 bg-red-500/10 px-2.5 py-1 text-xs font-medium text-red-400 transition hover:bg-red-500/20"
          : "rounded-md border border-slate-700 bg-slate-800/60 px-2.5 py-1 text-xs font-medium text-slate-300 transition hover:border-slate-600 hover:bg-slate-800"
      }
    >
      {children}
    </button>
  );
}

function InfoCell({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-slate-700/60 bg-slate-950/50 px-3 py-2">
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
