import { useEffect, useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router";
import { useAuth } from "~/lib/auth-context";
import { ApiClientError, isGoogleLoginEnabled } from "~/lib/api";
import {
  AuthDivider,
  AuthLayout,
  AuthLink,
  GoogleSignInButton,
} from "~/components/auth-layout";
import { Alert } from "~/components/ui/alert";
import { Button } from "~/components/ui/button";
import { Input } from "~/components/ui/input";

export function meta() {
  return [
    { title: "Create account - SEO Toolkit" },
    { name: "description", content: "Create your SEO Toolkit account" },
  ];
}

export default function RegisterPage() {
  const { user, loading, register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from ?? "/";

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [googleEnabled, setGoogleEnabled] = useState(false);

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

    if (password !== confirmPassword) {
      setError("Passwords do not match");
      return;
    }

    setSubmitting(true);
    try {
      await register({
        email: email.trim(),
        password,
        confirmPassword,
        fullName: fullName.trim() || undefined,
      });
      navigate(from, { replace: true });
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Registration failed");
    } finally {
      setSubmitting(false);
    }
  }

  if (user) return null;

  return (
    <AuthLayout
      title="Create your account"
      subtitle="Get access to link shortener, QR codes, cloning, AMP, and cloaking tools."
      footer={<AuthLink prompt="Already have an account?" linkText="Sign in" to="/login" />}
    >
      {googleEnabled && (
        <>
          <GoogleSignInButton />
          <AuthDivider />
        </>
      )}

      <form className="space-y-4" onSubmit={handleSubmit}>
        {error && (
          <Alert tone="error">
            {error}
          </Alert>
        )}

        <Input
          label="Full name (optional)"
          type="text"
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
          placeholder="Your name"
          autoComplete="name"
        />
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
          placeholder="At least 8 characters"
          required
          minLength={8}
          autoComplete="new-password"
        />
        <Input
          label="Confirm password"
          type="password"
          value={confirmPassword}
          onChange={(e) => setConfirmPassword(e.target.value)}
          placeholder="Repeat password"
          required
          minLength={8}
          autoComplete="new-password"
        />

        <Button type="submit" variant="primary" size="lg" className="w-full" disabled={submitting}>
          {submitting ? "Creating account..." : "Create account"}
        </Button>
      </form>
    </AuthLayout>
  );
}
