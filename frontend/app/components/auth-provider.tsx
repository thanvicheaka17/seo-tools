import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { useNavigate } from "react-router";
import {
  getMe,
  login as apiLogin,
  logout as apiLogout,
  refreshSession,
  register as apiRegister,
  setUnauthorizedHandler,
} from "~/lib/api";
import { AuthContext, type AuthContextValue } from "~/lib/auth-context";
import { canAccessTool as checkToolAccess } from "~/lib/subscription";
import type { RegisterRequest, SubscriptionResponse, UserResponse } from "~/lib/types";

/** Renew the JWT cookie before it expires during long-running tools (e.g. clone). */
const SESSION_KEEPALIVE_MS = 15 * 60 * 1000;

function redirectToLogin(navigate: ReturnType<typeof useNavigate>, from?: string) {
  if (typeof window === "undefined") return;
  const path = window.location.pathname;
  if (path === "/login" || path === "/register") return;
  navigate("/login", {
    replace: true,
    state: from ? { from } : undefined,
  });
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const navigate = useNavigate();
  const [user, setUser] = useState<UserResponse | null>(null);
  const [subscription, setSubscription] = useState<SubscriptionResponse | null>(null);
  const [loading, setLoading] = useState(true);

  const clearSession = useCallback(() => {
    setUser(null);
    setSubscription(null);
  }, []);

  const refresh = useCallback(async () => {
    try {
      const me = await getMe();
      setUser(me.user);
      setSubscription(me.subscription);
    } catch {
      clearSession();
    }
  }, [clearSession]);

  const keepSessionAlive = useCallback(async () => {
    try {
      await refreshSession();
    } catch {
      clearSession();
      redirectToLogin(navigate, window.location.pathname);
    }
  }, [clearSession, navigate]);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      clearSession();
      redirectToLogin(navigate, window.location.pathname);
    });
    return () => setUnauthorizedHandler(null);
  }, [navigate, clearSession]);

  useEffect(() => {
    void refresh().finally(() => setLoading(false));
  }, [refresh]);

  // Sliding session: renew the cookie while the user stays on the app
  useEffect(() => {
    if (!user || typeof window === "undefined") return;

    const intervalId = window.setInterval(() => {
      void keepSessionAlive();
    }, SESSION_KEEPALIVE_MS);

    const onVisibility = () => {
      if (document.visibilityState === "visible") {
        void keepSessionAlive();
      }
    };
    document.addEventListener("visibilitychange", onVisibility);

    return () => {
      window.clearInterval(intervalId);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [user, keepSessionAlive]);

  const login = useCallback(async (email: string, password: string) => {
    await apiLogin(email, password);
    await refresh();
  }, [refresh]);

  const register = useCallback(async (data: RegisterRequest) => {
    await apiRegister(data);
    await refresh();
  }, [refresh]);

  const logout = useCallback(async () => {
    try {
      await apiLogout();
    } finally {
      setUser(null);
      setSubscription(null);
      navigate("/", { replace: true });
    }
  }, [navigate]);

  const canAccessTool = useCallback(
    (toolId: string) => checkToolAccess(toolId, subscription, user?.role),
    [subscription, user?.role],
  );

  const value = useMemo<AuthContextValue>(
    () => ({ user, subscription, loading, login, register, logout, refresh, canAccessTool }),
    [user, subscription, loading, login, register, logout, refresh, canAccessTool],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
