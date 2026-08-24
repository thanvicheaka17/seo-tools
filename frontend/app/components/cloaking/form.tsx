import { useState, type FormEvent } from "react";
import { scanCloaking } from "~/lib/api";
import type { CloakingScanResponse } from "~/lib/types";
import { useToast } from "../toast";
import { Button } from "../ui/button";
import { Card, CardHeader } from "../ui/card";
import { Input } from "../ui/input";

interface CloakingFormProps {
  onComplete: (result: CloakingScanResponse) => void;
}

export function CloakingForm({ onComplete }: CloakingFormProps) {
  const { showToast } = useToast();
  const [url, setUrl] = useState("");
  const [userAgent, setUserAgent] = useState("");
  const [referrer, setReferrer] = useState("");
  const [js, setJs] = useState("");
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const trimmed = url.trim();
    if (!trimmed) {
      showToast("Enter a URL to scan");
      return;
    }

    setSubmitting(true);
    try {
      const result = await scanCloaking(trimmed, {
        userAgent: userAgent.trim() || undefined,
        referrer: referrer.trim() || undefined,
        js: js.trim() || undefined,
      });
      onComplete(result);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Scan failed");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Card className="mb-6">
      <CardHeader
        title="Scan URL"
        description="Compare page content across user-agents, referrers, and JS rendering to detect cloaking."
      />
      <form className="space-y-4" onSubmit={handleSubmit}>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <Input
            type="url"
            label="Target URL"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            placeholder="https://example.com"
            required
            className="min-w-0 flex-1"
          />
          <Button type="submit" variant="primary" size="lg" disabled={submitting}>
            {submitting ? "Scanning..." : "Scan"}
          </Button>
        </div>

        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={() => setShowAdvanced((v) => !v)}
        >
          {showAdvanced ? "Hide advanced" : "Advanced options"}
        </Button>

        {showAdvanced && (
          <div className="grid gap-3 sm:grid-cols-3">
            <Input
              label="User agents"
              value={userAgent}
              onChange={(e) => setUserAgent(e.target.value)}
              placeholder="chrome, googlebot, mobile"
            />
            <Input
              label="Referrers"
              value={referrer}
              onChange={(e) => setReferrer(e.target.value)}
              placeholder="direct, google"
            />
            <Input
              label="JavaScript"
              value={js}
              onChange={(e) => setJs(e.target.value)}
              placeholder="off, on"
            />
          </div>
        )}
      </form>
    </Card>
  );
}
