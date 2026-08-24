import { useState } from "react";
import type { Route } from "./+types/amp";
import { ProtectedRoute } from "~/components/protected-route";
import { ToolAccessRoute } from "~/components/subscription/tool-access-route";
import { AmpForm } from "~/components/amp/form";
import { AmpResults } from "~/components/amp/results";
import type { AmpRunResult } from "~/lib/types";
import { AppShell } from "~/components/app-shell";
import { PageHeader } from "~/components/ui/page-header";

export function meta({}: Route.MetaArgs) {
  return [
    { title: "AMP Checker - SEO Toolkit" },
    {
      name: "description",
      content: "Convert cloned sites to AMP and validate with Google's official AMP HTML validator",
    },
  ];
}

export default function AmpPage() {
  const [result, setResult] = useState<AmpRunResult | null>(null);

  return (
    <ProtectedRoute>
      <ToolAccessRoute toolId="amp">
        <AppShell
          title="AMP Checker"
          description="Convert HTML to AMP and validate with Google's official validator"
        >
          <PageHeader
            title="AMP Checker"
            description="Upload a single HTML file or a ZIP of cloned sites (example.com, abc.com, …). We fix AMP issues and run the official validator."
          />
          <AmpForm onComplete={setResult} />
          <AmpResults result={result} />
        </AppShell>
      </ToolAccessRoute>
    </ProtectedRoute>
  );
}
