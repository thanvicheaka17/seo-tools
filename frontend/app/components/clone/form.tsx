import { useState, type FormEvent } from "react";
import { useToast } from "../toast";
import { Button } from "../ui/button";
import { Card } from "../ui/card";
import type { CloneFormValues } from "~/lib/types";

interface CloneFormProps {
  onSubmit: (values: CloneFormValues) => Promise<void>;
  /** Shorter input, to leave room for clones listed below. */
  compact?: boolean;
}

// The text is kept when leaving or refreshing the page, in this tab's session storage.
const URLS_STORAGE_KEY = "clone-urls";

function loadUrlsText(): string {
  try {
    return sessionStorage.getItem(URLS_STORAGE_KEY) ?? "";
  } catch {
    return ""; // Server render, or storage is blocked.
  }
}

function saveUrlsText(text: string) {
  try {
    sessionStorage.setItem(URLS_STORAGE_KEY, text);
  } catch {
    // Storage is blocked or full: the text just won't be remembered.
  }
}

/** Split pasted text into unique URLs: one per line, or separated by spaces or commas. */
function parseUrls(raw: string): string[] {
  const urls = raw
    .split(/\s+/)
    // Commas are legal inside a URL path, so only split where a new URL clearly starts.
    .flatMap((token) =>
      token.includes("/") ? token.split(/[,;]+(?=https?:\/\/|$)/i) : token.split(/[,;]+/),
    )
    .filter(Boolean);
  return [...new Set(urls)];
}

export function CloneForm({ onSubmit, compact = false }: CloneFormProps) {
  const { showToast } = useToast();
  const [urlsText, setUrlsText] = useState(loadUrlsText);
  const [submitting, setSubmitting] = useState(false);
  const urlCount = parseUrls(urlsText).length;

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const urls = parseUrls(urlsText);
    if (!urls.length) {
      showToast("Enter at least one URL");
      return;
    }

    setSubmitting(true);
    try {
      await onSubmit({ urls });
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Clone failed");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Card className="p-6">
      <form onSubmit={handleSubmit}>
        <textarea
          id="clone-urls"
          value={urlsText}
          onChange={(e) => {
            setUrlsText(e.target.value);
            saveUrlsText(e.target.value);
          }}
          placeholder={"https://example.com\nhttps://example2.com\nhttps://example3.com\n..."}
          required
          rows={compact ? 4 : 10}
          spellCheck={false}
          aria-label="Website URLs"
          className="max-h-[70vh] min-h-24 w-full resize-y rounded-lg border border-border bg-surface-raised px-3.5 py-3 text-sm text-foreground placeholder:text-foreground-subtle focus:border-foreground focus:outline-none focus:ring-1 focus:ring-foreground/20"
        />

        <div className="mt-4 flex items-center justify-between gap-4">
          <p className="text-xs text-foreground-subtle">
            {urlCount > 0
              ? `${urlCount} URL${urlCount === 1 ? "" : "s"} entered. `
              : "Paste as many URLs as you need, separated by new lines, spaces or commas. "}
            Clones up to 50 pages per site.
          </p>
          <Button type="submit" variant="primary" disabled={submitting}>
            {submitting ? "Starting..." : "Clone"}
          </Button>
        </div>
      </form>
    </Card>
  );
}
