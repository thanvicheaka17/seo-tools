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

  return (
    <ProtectedRoute>
      {!loading && user?.role === "super_admin" ? children : null}
    </ProtectedRoute>
  );
}
