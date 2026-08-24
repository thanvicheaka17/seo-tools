import { useState, type FormEvent } from "react";
import { useToast } from "../toast";
import { Button } from "../ui/button";
import { Card } from "../ui/card";
import type { CloneFormValues } from "~/lib/types";

interface CloneFormProps {
  onSubmit: (values: CloneFormValues) => Promise<void>;
}

function parseUrls(raw: string): string[] {
  return raw
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);
}

export function CloneForm({ onSubmit }: CloneFormProps) {
  const { showToast } = useToast();
  const [urlsText, setUrlsText] = useState("");
  const [submitting, setSubmitting] = useState(false);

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
          onChange={(e) => setUrlsText(e.target.value)}
          placeholder={"https://example.com\nhttps://example2.com\nhttps://example3.com\n..."}
          required
          rows={4}
          aria-label="Website URLs"
          className="w-full resize-none rounded-lg border border-border bg-surface-raised px-3.5 py-3 text-sm text-foreground placeholder:text-foreground-subtle focus:border-foreground focus:outline-none focus:ring-1 focus:ring-foreground/20"
        />

        <div className="mt-4 flex justify-between">
          <p className="text-xs text-foreground-subtle">
            Clones up to 50 pages per site with parallel asset downloads.
          </p>
          <Button type="submit" variant="primary" disabled={submitting}>
            {submitting ? "Starting..." : "Clone"}
          </Button>
        </div>
      </form>
    </Card>
  );
}
