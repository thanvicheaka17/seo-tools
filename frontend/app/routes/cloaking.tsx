import { useState } from "react";
import type { Route } from "./+types/cloaking";
import type { CloakingScanResponse } from "~/lib/types";
import { ProtectedRoute } from "~/components/protected-route";
import { ToolAccessRoute } from "~/components/subscription/tool-access-route";
import { CloakingForm } from "~/components/cloaking/form";
import { CloakingResults } from "~/components/cloaking/results";
import { AppShell } from "~/components/app-shell";
import { PageHeader } from "~/components/ui/page-header";

export function meta({}: Route.MetaArgs) {
  return [
    { title: "Cloaking Checker - SEO Toolkit" },
    {
      name: "description",
      content: "Detect SEO cloaking across bots, referrers, and JavaScript rendering",
    },
  ];
}

export default function CloakingPage() {
  const [result, setResult] = useState<CloakingScanResponse | null>(null);

  return (
    <ProtectedRoute>
      <ToolAccessRoute toolId="cloaking">
        <AppShell
          title="Cloaking Checker"
          description="Detect SEO cloaking across bots, referrers, and JS"
        >
          <PageHeader
            title="Cloaking Checker"
            description="Fetches the same URL under different user-agents, referrers, and JS settings, then compares content similarity."
          />
          <CloakingForm onComplete={setResult} />
          <CloakingResults result={result} />
        </AppShell>
      </ToolAccessRoute>
    </ProtectedRoute>
  );
}
