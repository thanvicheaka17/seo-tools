import { createContext, useContext } from "react";
import type { RegisterRequest, SubscriptionResponse, UserResponse } from "~/lib/types";

export interface AuthContextValue {
  user: UserResponse | null;
  subscription: SubscriptionResponse | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (data: RegisterRequest) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
  canAccessTool: (toolId: string) => boolean;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return ctx;
}
