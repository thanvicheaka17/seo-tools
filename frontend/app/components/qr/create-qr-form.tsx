import { useState, type FormEvent } from "react";
import { createQr } from "~/lib/api";
import { useToast } from "../toast";

interface CreateQrFormProps {
  onCreated: () => Promise<void>;
}

export function CreateQrForm({ onCreated }: CreateQrFormProps) {
  const { showToast } = useToast();
  const [content, setContent] = useState("");
  const [fillColor, setFillColor] = useState("#000000");
  const [backColor, setBackColor] = useState("#ffffff");
  const [logo, setLogo] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      const formData = new FormData();
      formData.append("content", content.trim());
      formData.append("fill_color", fillColor);
      formData.append("back_color", backColor);
      if (logo) {
        formData.append("logo", logo);
      }
      const result = await createQr(formData);
      showToast(`QR code #${result.id} created`);
      setContent("");
      setLogo(null);
      await onCreated();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to create QR code");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="mb-6 rounded-xl border border-slate-800 bg-slate-900/70 p-5 shadow-sm backdrop-blur sm:p-6">
      <h2 className="mb-4 text-base font-semibold text-white">Generate QR Code</h2>
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={handleSubmit}>
        <label className="sm:col-span-2">
          <span className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-slate-500">
            Content / URL
          </span>
          <input
            type="text"
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder="https://example.com"
            required
            className="w-full rounded-lg border border-slate-700 bg-slate-800/80 px-3.5 py-2.5 text-sm text-slate-100 placeholder:text-slate-500 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
          />
        </label>
        <label>
          <span className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-slate-500">
            Foreground
          </span>
          <input
            type="color"
            value={fillColor}
            onChange={(e) => setFillColor(e.target.value)}
            className="h-10 w-full cursor-pointer rounded-lg border border-slate-700 bg-slate-800/80"
          />
        </label>
        <label>
          <span className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-slate-500">
            Background
          </span>
          <input
            type="color"
            value={backColor}
            onChange={(e) => setBackColor(e.target.value)}
            className="h-10 w-full cursor-pointer rounded-lg border border-slate-700 bg-slate-800/80"
          />
        </label>
        <label className="sm:col-span-2">
          <span className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-slate-500">
            Logo (optional)
          </span>
          <input
            type="file"
            accept="image/*"
            onChange={(e) => setLogo(e.target.files?.[0] ?? null)}
            className="w-full text-sm text-slate-400 file:mr-3 file:rounded-md file:border-0 file:bg-indigo-600 file:px-3 file:py-2 file:text-sm file:font-medium file:text-white hover:file:bg-indigo-500"
          />
        </label>
        <div className="sm:col-span-2">
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-lg shadow-indigo-600/20 transition hover:bg-indigo-500 disabled:opacity-60"
          >
            {submitting ? "Generating..." : "Generate QR"}
          </button>
        </div>
      </form>
    </section>
  );
}
