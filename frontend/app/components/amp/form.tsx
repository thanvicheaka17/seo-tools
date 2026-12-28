import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { inspectAmpUpload, uploadAmpFile, validateAmpHtml } from "~/lib/api";
import { readDroppedFile } from "~/lib/dropped-files";
import type { AmpInspectUploadResponse } from "~/lib/types";
import { useToast } from "../toast";
import { Button } from "../ui/button";
import { Card, CardHeader } from "../ui/card";
import { ToolIcon } from "../ui/icons";
import type { AmpFormAction, AmpInputMode, AmpRunResult } from "~/lib/types";

const ACCEPT = ".html,.htm,.zip";
const ACTION_OPTIONS: { value: AmpFormAction; label: string; hint: string }[] = [
  { value: "fix-validate", label: "Fix & validate", hint: "Convert to AMP, then run the validator" },
  { value: "fix", label: "Fix only", hint: "Convert HTML to AMP without validation" },
  { value: "validate", label: "Validate only", hint: "Check existing AMP HTML as-is" },
];

interface AmpFormProps {
  onComplete: (result: AmpRunResult) => void;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function isAcceptedFile(file: File): boolean {
  const name = file.name.toLowerCase();
  return name.endsWith(".html") || name.endsWith(".htm") || name.endsWith(".zip");
}

export function AmpForm({ onComplete }: AmpFormProps) {
  const { showToast } = useToast();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [mode, setMode] = useState<AmpInputMode>("upload");
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<AmpInspectUploadResponse | null>(null);
  const [inspecting, setInspecting] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const [action, setAction] = useState<AmpFormAction>("fix-validate");
  const [html, setHtml] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const clearFile = useCallback(() => {
    setFile(null);
    setPreview(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  }, []);

  const loadFile = useCallback(
    async (next: File) => {
      if (!isAcceptedFile(next)) {
        showToast("Only .html, .htm, and .zip files are supported", "warning");
        return;
      }

      setFile(next);
      setPreview(null);
      setInspecting(true);
      try {
        const data = await inspectAmpUpload(next);
        setPreview(data);
      } catch (err) {
        clearFile();
        showToast(err instanceof Error ? err.message : "Could not read file", "error");
      } finally {
        setInspecting(false);
      }
    },
    [clearFile, showToast],
  );

  // Accept drops anywhere on the page: a near miss would otherwise make the
  // browser open the file instead of uploading it.
  useEffect(() => {
    if (mode !== "upload" || submitting) return;

    function onDragOver(e: DragEvent) {
      e.preventDefault();
      setDragOver(true);
    }
    function onDragLeave(e: DragEvent) {
      if (!e.relatedTarget) setDragOver(false); // left the window
    }
    async function onDrop(e: DragEvent) {
      e.preventDefault();
      setDragOver(false);
      if (!e.dataTransfer) return;
      try {
        const dropped = await readDroppedFile(e.dataTransfer);
        if (dropped) await loadFile(dropped);
        else showToast("No file received. Drag it from your file manager, or use browse.", "warning");
      } catch (err) {
        showToast(err instanceof Error ? err.message : "Could not read the dropped file", "error");
      }
    }

    window.addEventListener("dragover", onDragOver);
    window.addEventListener("dragleave", onDragLeave);
    window.addEventListener("drop", onDrop);
    return () => {
      window.removeEventListener("dragover", onDragOver);
      window.removeEventListener("dragleave", onDragLeave);
      window.removeEventListener("drop", onDrop);
    };
  }, [mode, submitting, loadFile, showToast]);

  async function handleUploadSubmit(e: FormEvent) {
    e.preventDefault();
    if (!file) {
      showToast("Choose an HTML or ZIP file to upload", "warning");
      return;
    }

    const fix = action !== "validate";
    const validate = action !== "fix";

    setSubmitting(true);
    try {
      const data = await uploadAmpFile(file, { fix, validate });
      onComplete({ mode: "upload", data });
    } catch (err) {
      showToast(err instanceof Error ? err.message : "AMP process failed", "error");
    } finally {
      setSubmitting(false);
    }
  }

  async function handlePasteSubmit(e: FormEvent) {
    e.preventDefault();
    if (!html.trim()) {
      showToast("Paste AMP HTML to validate", "warning");
      return;
    }

    setSubmitting(true);
    try {
      const data = await validateAmpHtml(html);
      onComplete({ mode: "html", data });
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Validation failed", "error");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Card className="mb-6">
      <CardHeader
        title="Upload & convert"
        description="ZIP archives can contain multiple site folders - each with its own index.html and assets."
      />

      <div className="mb-6 flex flex-wrap gap-2">
        <Button
          type="button"
          variant={mode === "upload" ? "primary" : "secondary"}
          size="sm"
          onClick={() => setMode("upload")}
        >
          File upload
        </Button>
        <Button
          type="button"
          variant={mode === "paste" ? "primary" : "secondary"}
          size="sm"
          onClick={() => setMode("paste")}
        >
          Paste HTML
        </Button>
      </div>

      {mode === "upload" ? (
        <form className="space-y-6" onSubmit={handleUploadSubmit}>
          <div
            className={`relative rounded-lg border-2 border-dashed px-6 py-10 text-center transition-colors ${
              dragOver
                ? "border-foreground bg-surface-overlay"
                : "border-border bg-surface hover:border-foreground/40"
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept={ACCEPT}
              className="sr-only"
              onChange={(e) => {
                const picked = e.target.files?.[0];
                if (picked) void loadFile(picked);
              }}
            />

            <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-surface-overlay text-foreground">
              <ToolIcon name="amp" className="h-6 w-6" />
            </div>

            <p className="text-sm font-medium text-foreground">
              Drop your file or folder here, or{" "}
              <button
                type="button"
                className="text-foreground underline-offset-2 hover:underline"
                onClick={() => fileInputRef.current?.click()}
              >
                browse
              </button>
            </p>
            <p className="mt-2 text-xs text-foreground-muted">
              Accepts <span className="font-mono">.html</span>,{" "}
              <span className="font-mono">.zip</span>, or a site folder like{" "}
              <span className="font-mono">example.com/index.html</span>
            </p>
          </div>

          {file && (
            <div className="rounded-lg border border-border/60 bg-surface p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-foreground">{file.name}</p>
                  <p className="mt-1 text-xs text-foreground-muted">{formatBytes(file.size)}</p>
                </div>
                <Button type="button" variant="ghost" size="sm" onClick={clearFile}>
                  Remove
                </Button>
              </div>

              {inspecting ? (
                <p className="mt-4 text-sm text-foreground-muted">Scanning archive…</p>
              ) : preview ? (
                <div className="mt-4 space-y-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-md bg-surface-overlay px-2.5 py-0.5 text-xs font-medium uppercase tracking-wide text-foreground">
                      {preview.fileType}
                    </span>
                    <span className="text-xs text-foreground-muted">
                      {preview.sites.length} site{preview.sites.length === 1 ? "" : "s"} detected
                    </span>
                  </div>
                  <ul className="grid gap-2 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4">
                    {preview.sites.map((site) => (
                      <li
                        key={site}
                        className="flex items-center gap-2 rounded-lg border border-border/50 bg-surface-raised px-3 py-2 text-sm"
                      >
                        <span className="h-2 w-2 shrink-0 rounded-full bg-emerald-500" />
                        <span className="truncate font-medium text-foreground">{site}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </div>
          )}

          <Button
            type="submit"
            variant="primary"
            size="lg"
            disabled={submitting || !file || inspecting || !preview}
          >
            {submitting ? "Processing…" : "Run AMP checker"}
          </Button>
        </form>
      ) : (
        <form className="space-y-4" onSubmit={handlePasteSubmit}>
          <label className="block">
            <span className="mb-1.5 block text-sm font-medium text-foreground">AMP HTML</span>
            <textarea
              value={html}
              onChange={(e) => setHtml(e.target.value)}
              rows={14}
              placeholder="<!doctype html>&#10;<html ⚡>…"
              className="w-full rounded-lg border border-border bg-surface px-3 py-3 font-mono text-sm text-foreground placeholder:text-foreground-subtle focus:border-foreground focus:outline-none focus:ring-1 focus:ring-foreground/20"
            />
          </label>
          <p className="text-xs text-foreground-muted">
            Paste already-converted AMP HTML to validate without uploading a file.
          </p>
          <Button type="submit" variant="primary" size="lg" disabled={submitting}>
            {submitting ? "Validating…" : "Validate HTML"}
          </Button>
        </form>
      )}
    </Card>
  );
}
