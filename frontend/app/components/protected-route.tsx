import { useEffect, type ReactNode } from "react";
import { useLocation, useNavigate } from "react-router";
import { useAuth } from "~/lib/auth-context";

export function ProtectedRoute({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  useEffect(() => {
    if (loading || user) return;
    navigate("/login", {
      replace: true,
      state: { from: location.pathname },
    });
  }, [loading, user, navigate, location.pathname]);

  if (loading || !user) return null;

  return children;
}
