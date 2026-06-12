import { useEffect, useRef, useState, type FormEvent } from "react";
import { createQr } from "~/lib/api";
import { COLOR_PRESETS, generateQrPreview } from "~/lib/qr-preview";
import { useToast } from "../toast";
import { Button } from "../ui/button";
import { Card, CardHeader } from "../ui/card";
import { Input } from "../ui/input";

interface CreateQrFormProps {
  onCreated: () => Promise<void>;
}

export function CreateQrForm({ onCreated }: CreateQrFormProps) {
  const { showToast } = useToast();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [content, setContent] = useState("");
  const [fillColor, setFillColor] = useState("#000000");
  const [backColor, setBackColor] = useState("#ffffff");
  const [logo, setLogo] = useState<File | null>(null);
  const [logoPreviewUrl, setLogoPreviewUrl] = useState<string | null>(null);
  const [previewDataUrl, setPreviewDataUrl] = useState<string | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!logo) {
      setLogoPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(logo);
    setLogoPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [logo]);

  useEffect(() => {
    const trimmed = content.trim();
    if (!trimmed) {
      setPreviewDataUrl(null);
      setPreviewLoading(false);
      return;
    }

    let cancelled = false;
    setPreviewLoading(true);

    const timer = window.setTimeout(() => {
      void generateQrPreview({
        content: trimmed.startsWith("http") ? trimmed : `https://${trimmed}`,
        fillColor,
        backColor,
        logoUrl: logoPreviewUrl,
      })
        .then((dataUrl) => {
          if (!cancelled) setPreviewDataUrl(dataUrl);
        })
        .catch(() => {
          if (!cancelled) setPreviewDataUrl(null);
        })
        .finally(() => {
          if (!cancelled) setPreviewLoading(false);
        });
    }, 200);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [content, fillColor, backColor, logoPreviewUrl]);

  function clearLogo() {
    setLogo(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      const formData = new FormData();
      formData.append("content", content.trim());
      formData.append("fill_color", fillColor);
      formData.append("back_color", backColor);
      if (logo) formData.append("logo", logo);

      const result = await createQr(formData);
      showToast(`QR code #${result.id} created`);
      setContent("");
      clearLogo();
      await onCreated();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to create QR code");
    } finally {
      setSubmitting(false);
    }
  }

  const hasContent = Boolean(content.trim());

  return (
    <Card className="mb-6">
      <CardHeader
        title="Generate QR Code"
        description="Customize colors and logo — preview updates as you edit."
      />

      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_280px]">
        <form className="space-y-5" onSubmit={handleSubmit}>
          <Input
            label="Content / URL"
            type="text"
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder="https://example.com"
            required
          />

          <div>
            <span className="mb-2 block text-xs font-medium uppercase tracking-wide text-slate-500">
              Color presets
            </span>
            <div className="flex flex-wrap gap-2">
              {COLOR_PRESETS.map((preset) => (
                <button
                  key={preset.name}
                  type="button"
                  title={preset.name}
                  onClick={() => {
                    setFillColor(preset.fill);
                    setBackColor(preset.back);
                  }}
                  className={`flex items-center gap-2 rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
                    fillColor === preset.fill && backColor === preset.back
                      ? "border-indigo-500/50 bg-indigo-600/15 text-indigo-300"
                      : "border-slate-700/80 bg-slate-800/40 text-slate-400 hover:border-slate-600 hover:text-slate-200"
                  }`}
                >
                  <span
                    className="h-4 w-4 rounded border border-slate-600"
                    style={{
                      background: `linear-gradient(135deg, ${preset.fill} 50%, ${preset.back} 50%)`,
                    }}
                  />
                  {preset.name}
                </button>
              ))}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <ColorField
              label="Foreground"
              value={fillColor}
              onChange={setFillColor}
            />
            <ColorField
              label="Background"
              value={backColor}
              onChange={setBackColor}
            />
          </div>

          <div>
            <span className="mb-2 block text-xs font-medium uppercase tracking-wide text-slate-500">
              Logo (optional)
            </span>
            <div className="flex flex-wrap items-center gap-3">
              <label className="cursor-pointer">
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/*"
                  className="sr-only"
                  onChange={(e) => setLogo(e.target.files?.[0] ?? null)}
                />
                <span className="inline-flex items-center rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white transition hover:bg-indigo-500">
                  Choose image
                </span>
              </label>
              {logo ? (
                <div className="flex items-center gap-2 rounded-lg border border-slate-700/80 bg-slate-800/40 px-3 py-1.5">
                  {logoPreviewUrl && (
                    <img
                      src={logoPreviewUrl}
                      alt=""
                      className="h-8 w-8 rounded object-cover"
                    />
                  )}
                  <span className="max-w-[140px] truncate text-sm text-slate-300">
                    {logo.name}
                  </span>
                  <button
                    type="button"
                    onClick={clearLogo}
                    className="text-xs text-slate-500 hover:text-red-400"
                  >
                    Remove
                  </button>
                </div>
              ) : (
                <span className="text-sm text-slate-500">PNG, JPG, or SVG</span>
              )}
            </div>
          </div>

          <Button type="submit" variant="primary" size="lg" disabled={submitting || !hasContent}>
            {submitting ? "Generating..." : "Generate QR"}
          </Button>
        </form>

        <QrPreviewPanel
          previewDataUrl={previewDataUrl}
          loading={previewLoading}
          hasContent={hasContent}
          fillColor={fillColor}
          backColor={backColor}
        />
      </div>
    </Card>
  );
}

function ColorField({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <div className="rounded-xl border border-slate-800/80 bg-slate-950/40 p-3">
      <span className="mb-2 block text-xs font-medium uppercase tracking-wide text-slate-500">
        {label}
      </span>
      <div className="flex items-center gap-3">
        <label
          className="relative h-11 w-11 shrink-0 cursor-pointer overflow-hidden rounded-lg border border-slate-600 shadow-inner"
          style={{ backgroundColor: value }}
        >
          <input
            type="color"
            value={value}
            onChange={(e) => onChange(e.target.value)}
            className="absolute inset-0 h-full w-full cursor-pointer opacity-0"
          />
        </label>
        <input
          type="text"
          value={value}
          onChange={(e) => {
            const v = e.target.value;
            if (/^#[0-9A-Fa-f]{6}$/i.test(v)) onChange(v);
          }}
          onBlur={(e) => {
            const v = e.target.value;
            if (!/^#[0-9A-Fa-f]{6}$/i.test(v)) e.target.value = value;
          }}
          maxLength={7}
          className="min-w-0 flex-1 rounded-lg border border-slate-700/80 bg-slate-800/80 px-3 py-2 font-mono text-sm text-slate-200 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
          spellCheck={false}
        />
      </div>
    </div>
  );
}

function QrPreviewPanel({
  previewDataUrl,
  loading,
  hasContent,
  fillColor,
  backColor,
}: {
  previewDataUrl: string | null;
  loading: boolean;
  hasContent: boolean;
  fillColor: string;
  backColor: string;
}) {
  return (
    <div className="flex flex-col">
      <span className="mb-3 text-xs font-medium uppercase tracking-wide text-slate-500">
        Live preview
      </span>
      <div
        className="relative flex flex-1 flex-col items-center justify-center rounded-xl border border-slate-800/80 p-5"
        style={{ backgroundColor: backColor }}
      >
        <div className="absolute inset-0 rounded-xl bg-[radial-gradient(circle_at_50%_0%,rgba(99,102,241,0.08),transparent_60%)]" />

        {!hasContent ? (
          <div className="relative z-10 flex flex-col items-center gap-3 py-8 text-center">
            <div className="flex h-16 w-16 items-center justify-center rounded-2xl border border-dashed border-slate-400/40 bg-slate-800/80">
              <QrPlaceholderIcon className="h-8 w-8 text-slate-400" />
            </div>
            <p className="text-sm text-slate-500">Enter a URL to see preview</p>
          </div>
        ) : loading && !previewDataUrl ? (
          <div className="relative z-10 flex flex-col items-center gap-3 py-12">
            <div className="h-10 w-10 animate-spin rounded-full border-2 border-slate-300 border-t-indigo-500" />
            <p className="text-sm text-slate-500">Updating preview...</p>
          </div>
        ) : previewDataUrl ? (
          <div className="relative z-10">
            <img
              src={previewDataUrl}
              alt="QR code preview"
              className="h-auto w-full max-w-[220px] rounded-lg shadow-lg ring-1 ring-black/5"
            />
            {loading && (
              <div className="absolute inset-0 flex items-center justify-center rounded-lg bg-white/60">
                <div className="h-6 w-6 animate-spin rounded-full border-2 border-slate-300 border-t-indigo-500" />
              </div>
            )}
          </div>
        ) : (
          <p className="relative z-10 text-sm text-red-400">Could not render preview</p>
        )}

        {hasContent && previewDataUrl && !loading && (
          <p
            className="relative z-10 mt-4 max-w-full truncate text-center text-xs font-mono"
            style={{ color: fillColor }}
          >
            Scan ready
          </p>
        )}
      </div>
    </div>
  );
}

function QrPlaceholderIcon({ className }: { className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" strokeWidth="1.5" stroke="currentColor">
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M3.75 4.875c0-.621.504-1.125 1.125-1.125h4.5c.621 0 1.125.504 1.125 1.125v4.5c0 .621-.504 1.125-1.125 1.125h-4.5A1.125 1.125 0 0 1 3.75 9.375v-4.5ZM3.75 14.625c0-.621.504-1.125 1.125-1.125h4.5c.621 0 1.125.504 1.125 1.125v4.5c0 .621-.504 1.125-1.125 1.125h-4.5a1.125 1.125 0 0 1-1.125-1.125v-4.5ZM13.5 4.875c0-.621.504-1.125 1.125-1.125h4.5c.621 0 1.125.504 1.125 1.125v4.5c0 .621-.504 1.125-1.125 1.125h-4.5A1.125 1.125 0 0 1 13.5 9.375v-4.5Z"
      />
      <path strokeLinecap="round" strokeLinejoin="round" d="M6.75 6.75h.75v.75h-.75v-.75ZM6.75 16.5h.75v.75h-.75v-.75ZM16.5 6.75h.75v.75h-.75v-.75ZM13.5 13.5h.75v.75h-.75v-.75ZM19.5 13.5h.75v.75h-.75v-.75Z" />
    </svg>
  );
}
