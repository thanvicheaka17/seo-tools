import { useEffect, useState, type FormEvent } from "react";
import { useLocation, useNavigate, useSearchParams } from "react-router";
import { useAuth } from "~/lib/auth-context";
import { ApiClientError, isGoogleLoginEnabled } from "~/lib/api";
import {
  AuthDivider,
  AuthLayout,
  AuthLink,
  GoogleSignInButton,
} from "~/components/auth-layout";
import { Button } from "~/components/ui/button";
import { Input } from "~/components/ui/input";

const ERROR_MESSAGES: Record<string, string> = {
  google_denied: "Google sign-in was cancelled.",
  google_failed: "Google sign-in failed. Please try again.",
  email_already_linked: "This email is linked to another account.",
};

export function meta() {
  return [
    { title: "Sign in — SEO Toolkit" },
    { name: "description", content: "Sign in to SEO Toolkit" },
  ];
}

export default function LoginPage() {
  const { user, loading, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const from = (location.state as { from?: string } | null)?.from ?? "/";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [googleEnabled, setGoogleEnabled] = useState(false);

  useEffect(() => {
    const oauthError = searchParams.get("error");
    if (oauthError) {
      setError(ERROR_MESSAGES[oauthError] ?? "Sign in failed");
    }
  }, [searchParams]);

  useEffect(() => {
    void isGoogleLoginEnabled().then(setGoogleEnabled);
  }, []);

  useEffect(() => {
    if (!loading && user) {
      navigate(from, { replace: true });
    }
  }, [loading, user, from, navigate]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email.trim(), password);
      navigate(from, { replace: true });
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Sign in failed");
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-dvh w-full items-center justify-center bg-slate-950 text-slate-400">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-slate-700 border-t-indigo-500" />
      </div>
    );
  }

  if (user) return null;

  return (
    <AuthLayout
      title="SEO Toolkit"
      subtitle="Sign in to manage your SEO tools"
      footer={<AuthLink prompt="Don't have an account?" linkText="Create one" to="/register" />}
    >
      {googleEnabled && (
        <>
          <GoogleSignInButton />
          <AuthDivider />
        </>
      )}

      <form className="space-y-4" onSubmit={handleSubmit}>
        <Input
          label="Email"
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="you@example.com"
          required
          autoComplete="email"
        />
        <Input
          label="Password"
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          placeholder="••••••••"
          required
          autoComplete="current-password"
        />

        {error && (
          <p className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-sm text-red-300">
            {error}
          </p>
        )}

        <Button type="submit" variant="primary" size="lg" className="w-full" disabled={submitting}>
          {submitting ? "Signing in..." : "Sign in"}
        </Button>
      </form>
    </AuthLayout>
  );
}
