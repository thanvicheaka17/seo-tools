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

  if (loading || !user) {
    return (
      <ProtectedRoute>
        <div />
      </ProtectedRoute>
    );
  }

  if (!canAccessTool(toolId)) {
    return (
      <div className="flex min-h-dvh w-full flex-col items-center justify-center gap-4 bg-slate-950 px-4 text-center text-slate-400">
        <p className="text-sm">This tool requires a Pro subscription.</p>
        <Link
          to="/pricing"
          className="inline-flex items-center justify-center rounded-lg border border-transparent bg-indigo-600 px-4 py-2 text-sm font-medium text-white shadow-lg shadow-indigo-600/20 hover:bg-indigo-500"
        >
          View plans
        </Link>
      </div>
    );
  }

  return <>{children}</>;
}
