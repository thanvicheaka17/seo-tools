import { useEffect, type ReactNode } from "react";
import { Link, useNavigate } from "react-router";
import { useAuth } from "~/lib/auth-context";
import { ProtectedRoute } from "~/components/protected-route";

export function ToolAccessRoute({
  toolId,
  children,
}: {
  toolId: string;
  children: ReactNode;
}) {
  const { user, loading, canAccessTool } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    if (loading || !user || canAccessTool(toolId)) return;
    navigate("/pricing", { replace: true, state: { tool: toolId } });
  }, [loading, user, canAccessTool, toolId, navigate]);

  return (
    <ProtectedRoute>
      {loading || !user ? null : !canAccessTool(toolId) ? (
        <div className="flex min-h-dvh w-full flex-col items-center justify-center gap-4 bg-surface px-4 text-center text-foreground-muted">
          <p className="text-sm">This tool requires a Pro subscription.</p>
          <Link
            to="/pricing"
            className="inline-flex items-center justify-center rounded-md border border-transparent bg-brand px-4 py-2 text-sm font-medium text-brand-contrast hover:bg-brand-hover"
          >
            View plans
          </Link>
        </div>
      ) : (
        children
      )}
    </ProtectedRoute>
  );
}
