import { Link } from "react-router";
import { getApiBase } from "~/lib/config";
import { ThemeToggle } from "./theme-toggle";
import { ToolIcon } from "./ui/icons";

const HIGHLIGHTS = [
  {
    title: "Links & tracking",
    body: "Short URLs with click and geo insights in one place.",
    accent: "bg-sky-500",
  },
  {
    title: "QR & creative assets",
    body: "Brand-ready codes for print, packaging, and campaigns.",
    accent: "bg-amber-500",
  },
  {
    title: "Technical SEO checks",
    body: "AMP validation and cloaking analysis when speed matters.",
    accent: "bg-emerald-500",
  },
];

export function AuthLayout({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string;
  subtitle: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
}) {
  return (
    <div className="relative min-h-dvh w-full overflow-x-hidden bg-surface font-sans text-foreground antialiased">
      <div className="landing-grid pointer-events-none absolute inset-0 opacity-50" aria-hidden />
      <div className="pointer-events-none absolute inset-0 overflow-hidden" aria-hidden>
        <div className="landing-orb absolute -left-24 top-10 h-72 w-72 rounded-full bg-sky-500/10 blur-3xl" />
        <div className="landing-orb landing-orb-b absolute -right-16 bottom-10 h-72 w-72 rounded-full bg-emerald-500/10 blur-3xl" />
      </div>

      <header className="relative z-10 flex h-14 items-center justify-between px-4 sm:px-6 lg:px-8">
        <Link to="/" className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-md bg-brand">
            <ToolIcon name="logo" className="h-4 w-4 text-brand-contrast" />
          </div>
          <span className="text-sm font-semibold tracking-tight text-foreground">SEO Toolkit</span>
        </Link>
        <div className="flex items-center gap-2">
          <Link
            to="/"
            className="hidden rounded-md px-2.5 py-1.5 text-sm text-foreground-muted transition hover:bg-surface-overlay hover:text-foreground sm:inline-flex"
          >
            Back to home
          </Link>
          <ThemeToggle />
        </div>
      </header>

      <div className="relative z-10 mx-auto grid min-h-[calc(100dvh-3.5rem)] w-full max-w-8xl lg:grid-cols-2">
        {/* Brand panel */}
        <aside className="hidden flex-col justify-center px-8 py-12 lg:flex lg:px-12 xl:px-16">
          <p className="text-sm font-semibold tracking-tight text-foreground">SEO Toolkit</p>
          <h2 className="mt-4 max-w-md text-3xl font-semibold tracking-tight text-foreground xl:text-4xl">
            The workspace for{" "}
            <span className="text-sky-600 dark:text-sky-400">links</span>,{" "}
            <span className="text-amber-600 dark:text-amber-400">codes</span>, and{" "}
            <span className="text-emerald-600 dark:text-emerald-400">technical checks</span>.
          </h2>
          <p className="mt-4 max-w-md text-sm leading-relaxed text-foreground-muted">
            Sign in to open your tools, manage campaigns, and keep SEO workflows in one calm place.
          </p>
          <ul className="mt-10 max-w-md space-y-4">
            {HIGHLIGHTS.map((item) => (
              <li key={item.title} className="flex gap-3">
                <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-sm ${item.accent}`} />
                <div>
                  <p className="text-sm font-medium text-foreground">{item.title}</p>
                  <p className="mt-0.5 text-sm text-foreground-muted">{item.body}</p>
                </div>
              </li>
            ))}
          </ul>
        </aside>

        {/* Form panel */}
        <div className="flex items-center justify-center px-4 py-10 sm:px-6 lg:px-10 lg:py-12">
          <div className="w-full max-w-md rounded-xl border border-border bg-surface-raised/90 p-6 shadow-lg backdrop-blur-sm sm:p-8 dark:shadow-black/40">
            <div className="mb-6">
              <div className="mb-5 flex h-10 w-10 items-center justify-center rounded-md bg-brand lg:hidden">
                <ToolIcon name="logo" className="h-5 w-5 text-brand-contrast" />
              </div>
              <h1 className="text-2xl font-semibold tracking-tight text-foreground">{title}</h1>
              <p className="mt-2 text-sm leading-relaxed text-foreground-muted">{subtitle}</p>
            </div>

            {children}

            {footer && (
              <div className="mt-6 border-t border-border pt-6 text-center text-sm text-foreground-muted">
                {footer}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

export function GoogleSignInButton() {
  return (
    <a
      href={`${getApiBase()}/auth/google/login`}
      className="flex w-full items-center justify-center gap-3 rounded-md border border-border bg-surface px-4 py-2.5 text-sm font-medium text-foreground transition hover:bg-surface-overlay"
    >
      <GoogleIcon />
      Continue with Google
    </a>
  );
}

export function AuthDivider() {
  return (
    <div className="relative my-5">
      <div className="absolute inset-0 flex items-center">
        <div className="w-full border-t border-border" />
      </div>
      <div className="relative flex justify-center text-xs uppercase tracking-wide">
        <span className="bg-surface-raised px-2 text-foreground-subtle">or</span>
      </div>
    </div>
  );
}

function GoogleIcon() {
  return (
    <svg className="h-5 w-5" viewBox="0 0 24 24" aria-hidden="true">
      <path
        fill="#4285F4"
        d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
      />
      <path
        fill="#34A853"
        d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
      />
      <path
        fill="#FBBC05"
        d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
      />
      <path
        fill="#EA4335"
        d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
      />
    </svg>
  );
}

export function AuthLink({
  prompt,
  linkText,
  to,
}: {
  prompt: string;
  linkText: string;
  to: string;
}) {
  return (
    <p>
      {prompt}{" "}
      <Link
        to={to}
        className="font-medium text-sky-600 underline-offset-4 hover:underline dark:text-sky-400"
      >
        {linkText}
      </Link>
    </p>
  );
}
