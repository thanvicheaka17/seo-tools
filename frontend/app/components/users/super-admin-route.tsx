import { useEffect, type ReactNode } from "react";
import { useNavigate } from "react-router";
import { useAuth } from "~/lib/auth-context";
import { ProtectedRoute } from "~/components/protected-route";

export function SuperAdminRoute({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    if (loading || !user || user.role === "super_admin") return;
    navigate("/", { replace: true });
  }, [loading, user, navigate]);

  if (loading || !user) {
    return (
      <ProtectedRoute>
        <div />
      </ProtectedRoute>
    );
  }

  if (user.role !== "super_admin") {
    return (
      <div className="flex min-h-dvh w-full items-center justify-center bg-slate-950 text-slate-400">
        <p className="text-sm">Redirecting...</p>
      </div>
    );
  }

  return <>{children}</>;
}
