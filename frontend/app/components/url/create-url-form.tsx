import { useState, type FormEvent } from "react";
import { shortenUrl } from "~/lib/api";
import { useToast } from "../toast";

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
    <section className="mb-6 rounded-xl border border-slate-800 bg-slate-900/70 p-5 shadow-sm backdrop-blur sm:p-6">
      <h2 className="mb-4 text-base font-semibold text-white">Create Short URL</h2>
      <form className="flex flex-col gap-3 sm:flex-row sm:flex-wrap" onSubmit={handleSubmit}>
        <input
          type="url"
          value={originalUrl}
          onChange={(e) => setOriginalUrl(e.target.value)}
          placeholder="https://example.com/long-url"
          required
          className="min-w-0 flex-1 rounded-lg border border-slate-700 bg-slate-800/80 px-3.5 py-2.5 text-sm text-slate-100 placeholder:text-slate-500 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 sm:min-w-[280px]"
        />
        <input
          type="datetime-local"
          value={expiresAt}
          onChange={(e) => setExpiresAt(e.target.value)}
          title="Optional expiry"
          className="rounded-lg border border-slate-700 bg-slate-800/80 px-3.5 py-2.5 text-sm text-slate-100 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
        />
        <button
          type="submit"
          disabled={submitting}
          className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-lg shadow-indigo-600/20 transition hover:bg-indigo-500 disabled:opacity-60"
        >
          {submitting ? "Creating..." : "Shorten"}
        </button>
      </form>
    </section>
  );
}
