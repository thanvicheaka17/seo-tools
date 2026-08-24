import { useEffect, useState, type FormEvent } from "react";
import { shortenLink, updateShortLink } from "~/lib/api";
import type { ShortLinkResponse } from "~/lib/types";
import { useToast } from "../toast";
import { Button } from "../ui/button";
import { Input } from "../ui/input";
import { Modal } from "../ui/modal";

function toDatetimeLocalValue(iso: string | null): string {
  if (!iso) return "";
  const date = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

interface CreateLinkModalProps {
  open: boolean;
  onClose: () => void;
  onCreated: () => Promise<void>;
}

export function CreateLinkModal({ open, onClose, onCreated }: CreateLinkModalProps) {
  const { showToast } = useToast();
  const [originalUrl, setOriginalUrl] = useState("");
  const [expiresAt, setExpiresAt] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!open) {
      setOriginalUrl("");
      setExpiresAt("");
      setSubmitting(false);
    }
  }, [open]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      const body: { original_url: string; expiresAt?: string } = {
        original_url: originalUrl.trim(),
      };
      if (expiresAt) {
        body.expiresAt = new Date(expiresAt).toISOString();
      }
      const result = await shortenLink(body);
      showToast(`Created: ${result.short_code}`);
      onClose();
      await onCreated();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to create link");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Create Short URL"
      description="Paste a long URL to generate a trackable short link."
    >
      <form className="space-y-4" onSubmit={handleSubmit}>
        <div>
          <label htmlFor="original-url" className="mb-1.5 block text-sm font-medium text-foreground">
            Long URL
          </label>
          <Input
            id="original-url"
            type="url"
            value={originalUrl}
            onChange={(e) => setOriginalUrl(e.target.value)}
            placeholder="https://example.com/long-url"
            required
            autoFocus
          />
        </div>
        <div>
          <label htmlFor="expires-at" className="mb-1.5 block text-sm font-medium text-foreground">
            Expires <span className="font-normal text-foreground-muted">(optional)</span>
          </label>
          <Input
            id="expires-at"
            type="datetime-local"
            value={expiresAt}
            onChange={(e) => setExpiresAt(e.target.value)}
          />
        </div>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button type="submit" variant="primary" disabled={submitting}>
            {submitting ? "Creating..." : "Create link"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}

interface EditLinkModalProps {
  link: ShortLinkResponse | null;
  onClose: () => void;
  onSaved: () => Promise<void>;
}

export function EditLinkModal({ link, onClose, onSaved }: EditLinkModalProps) {
  const { showToast } = useToast();
  const [originalUrl, setOriginalUrl] = useState("");
  const [expiresAt, setExpiresAt] = useState("");
  const [isActive, setIsActive] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  const open = link !== null;

  useEffect(() => {
    if (!link) {
      setOriginalUrl("");
      setExpiresAt("");
      setIsActive(true);
      setSubmitting(false);
      return;
    }
    setOriginalUrl(link.original_url);
    setExpiresAt(toDatetimeLocalValue(link.expiresAt));
    setIsActive(link.isActive);
  }, [link]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!link) return;

    setSubmitting(true);
    try {
      await updateShortLink(link.short_code, {
        original_url: originalUrl.trim(),
        isActive,
        expiresAt: expiresAt ? new Date(expiresAt).toISOString() : null,
      });
      showToast(`Updated /${link.short_code}`);
      onClose();
      await onSaved();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to update link");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Edit Short Link"
      description={link ? `Update settings for /${link.short_code}` : undefined}
    >
      <form className="space-y-4" onSubmit={handleSubmit}>
        <div>
          <label htmlFor="edit-original-url" className="mb-1.5 block text-sm font-medium text-foreground">
            Long URL
          </label>
          <Input
            id="edit-original-url"
            type="url"
            value={originalUrl}
            onChange={(e) => setOriginalUrl(e.target.value)}
            placeholder="https://example.com/long-url"
            required
            autoFocus
          />
        </div>
        <div>
          <label htmlFor="edit-expires-at" className="mb-1.5 block text-sm font-medium text-foreground">
            Expires <span className="font-normal text-foreground-muted">(optional)</span>
          </label>
          <Input
            id="edit-expires-at"
            type="datetime-local"
            value={expiresAt}
            onChange={(e) => setExpiresAt(e.target.value)}
          />
        </div>
        <label className="flex cursor-pointer items-center gap-2 text-sm text-foreground">
          <input
            type="checkbox"
            checked={isActive}
            onChange={(e) => setIsActive(e.target.checked)}
            className="h-4 w-4 rounded border-border text-brand focus:ring-foreground"
          />
          Link is active
        </label>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button type="submit" variant="primary" disabled={submitting}>
            {submitting ? "Saving..." : "Save changes"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
