import { useState, type FormEvent } from "react";
import { shortenUrl } from "~/lib/api";
import { useToast } from "../toast";
import { Button } from "../ui/button";
import { Card, CardHeader } from "../ui/card";
import { Input } from "../ui/input";

interface CreateUrlFormProps {
  onCreated: () => Promise<void>;
}

export function CreateUrlForm({ onCreated }: CreateUrlFormProps) {
  const { showToast } = useToast();
  const [originalUrl, setOriginalUrl] = useState("");
  const [expiresAt, setExpiresAt] = useState("");
  const [submitting, setSubmitting] = useState(false);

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
      const result = await shortenUrl(body);
      showToast(`Created: ${result.short_code}`);
      setOriginalUrl("");
      setExpiresAt("");
      await onCreated();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to create link");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Card className="mb-6">
      <CardHeader
        title="Create Short URL"
        description="Paste a long URL to generate a trackable short link."
      />
      <form className="flex flex-col gap-3 sm:flex-row sm:flex-wrap" onSubmit={handleSubmit}>
        <Input
          type="url"
          value={originalUrl}
          onChange={(e) => setOriginalUrl(e.target.value)}
          placeholder="https://example.com/long-url"
          required
          className="min-w-0 flex-1 sm:min-w-[280px]"
        />
        <Input
          type="datetime-local"
          value={expiresAt}
          onChange={(e) => setExpiresAt(e.target.value)}
          title="Optional expiry"
          className="sm:w-auto"
        />
        <Button
          type="submit"
          variant="primary"
          size="lg"
          disabled={submitting}
        >
          {submitting ? "Creating..." : "Shorten"}
        </Button>
      </form>
    </Card>
  );
}
