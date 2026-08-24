import { useMemo, useState } from "react";
import { deleteShortLink, updateShortLink } from "~/lib/api";
import type { ShortLinkResponse } from "~/lib/types";
import { EditLinkModal } from "./form";
import { useConfirm } from "../confirm-dialog";
import { useToast } from "../toast";
import { Badge } from "../ui/badge";
import { Button } from "../ui/button";
import { CardHeader } from "../ui/card";
import { EmptyState } from "../ui/empty-state";
import { Input } from "../ui/input";

interface LinkShortenerTableProps {
  links: ShortLinkResponse[];
  onChanged: () => Promise<void>;
}

export function LinkShortenerTable({ links, onChanged }: LinkShortenerTableProps) {
  const { showToast } = useToast();
  const confirm = useConfirm();
  const [search, setSearch] = useState("");
  const [expanded, setExpanded] = useState<string | null>(null);
  const [editingLink, setEditingLink] = useState<ShortLinkResponse | null>(null);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return links;
    return links.filter(
      (item) =>
        item.short_code.toLowerCase().includes(q) ||
        item.original_url.toLowerCase().includes(q),
    );
  }, [search, links]);

  async function handleToggleActive(code: string, isActive: boolean) {
    try {
      await updateShortLink(code, { isActive });
      showToast(isActive ? "Link enabled" : "Link disabled", "success");
      await onChanged();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Update failed", "error");
    }
  }

  async function handleDelete(code: string) {
    const confirmed = await confirm({
      title: "Delete short link",
      message: `Delete link /${code}? This cannot be undone.`,
      confirmLabel: "Delete",
      variant: "danger",
    });
    if (!confirmed) return;
    try {
      await deleteShortLink(code);
      showToast("Link deleted", "success");
      await onChanged();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Delete failed", "error");
    }
  }

  function copyLink(url: string) {
    void navigator.clipboard.writeText(url).then(() => showToast("Copied to clipboard", "success"));
  }

  return (
    <section className="mb-6">
      <EditLinkModal
        link={editingLink}
        onClose={() => setEditingLink(null)}
        onSaved={onChanged}
      />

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
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 md:grid-cols-3 2xl:grid-cols-4">
          {filtered.map((item) => (
            <LinkCard
              key={item.id}
              item={item}
              expanded={expanded === item.short_code}
              onToggleDetails={() =>
                setExpanded((current) =>
                  current === item.short_code ? null : item.short_code,
                )
              }
              onCopy={() => copyLink(item.short_url)}
              onEdit={() => setEditingLink(item)}
              onToggleActive={(isActive) => handleToggleActive(item.short_code, isActive)}
              onDelete={() => handleDelete(item.short_code)}
            />
          ))}
        </div>
      )}
    </section>
  );
}

function LinkCard({
  item,
  expanded,
  onToggleDetails,
  onCopy,
  onEdit,
  onToggleActive,
  onDelete,
}: {
  item: ShortLinkResponse;
  expanded: boolean;
  onToggleDetails: () => void;
  onCopy: () => void;
  onEdit: () => void;
  onToggleActive: (isActive: boolean) => void;
  onDelete: () => void;
}) {
  return (
    <article className="flex flex-col rounded-lg border border-border bg-surface-raised p-4 shadow-sm transition hover:border-border-subtle dark:bg-surface-raised dark:shadow-none">
      <div className="mb-3 flex items-start justify-between gap-2">
        <StatusBadge item={item} />
        <span className="shrink-0 rounded-lg bg-surface-overlay px-2.5 py-1 text-xs font-bold text-foreground">
          {item.clicks} {item.clicks === 1 ? "click" : "clicks"}
        </span>
      </div>

      <a
        href={item.short_url}
        target="_blank"
        rel="noreferrer"
        className="mb-2 font-mono text-sm font-semibold text-accent hover:text-accent-hover"
      >
        /{item.short_code}
      </a>

      <p className="mb-4 line-clamp-2 text-sm text-foreground-muted" title={item.original_url}>
        {item.original_url}
      </p>

      <dl className="mb-4 grid grid-cols-2 gap-2 text-xs">
        <InfoCell label="Expires" value={item.expiresAt ? fmtDate(item.expiresAt) : "-"} />
        <InfoCell label="Created" value={fmtDate(item.createdAt)} />
      </dl>

      <div className="mt-auto flex flex-wrap gap-1.5 border-t border-border pt-3">
        <Button size="sm" onClick={onCopy}>Copy</Button>
        <Button size="sm" variant="secondary" onClick={onEdit}>
          Edit
        </Button>
        <Button size="sm" onClick={() => onToggleActive(!item.isActive)}>
          {item.isActive ? "Disable" : "Enable"}
        </Button>
        <Button size="sm" variant="danger-soft" onClick={onDelete}>
          Delete
        </Button>
      </div>

      {expanded && (
        <div className="mt-3 rounded-lg border border-border bg-surface-inset p-3">
          <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-foreground-subtle">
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

function StatusBadge({ item }: { item: ShortLinkResponse }) {
  if (!item.isActive) return <Badge tone="red">Inactive</Badge>;
  if (item.expiresAt && new Date(item.expiresAt) <= new Date()) {
    return <Badge tone="amber">Expired</Badge>;
  }
  return <Badge tone="green">Active</Badge>;
}

function InfoCell({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-border bg-surface-inset px-3 py-2">
      <p className="text-xs uppercase tracking-wide text-foreground-subtle">{label}</p>
      <p className="mt-1 truncate text-sm text-foreground" title={value}>
        {value}
      </p>
    </div>
  );
}

function fmtDate(val: string | null) {
  if (!val) return "-";
  return new Date(val).toLocaleDateString();
}
