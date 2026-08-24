import { Link } from "react-router";
import { ThemeToggle } from "./theme-toggle";

interface NotFoundPageProps {
  title?: string;
  description?: string;
  showDevStack?: string;
}

export function NotFoundPage({
  title = "404",
  description = "The page you requested could not be found.",
  showDevStack,
}: NotFoundPageProps) {
  return (
    <div className="relative flex min-h-dvh flex-col bg-surface font-sans text-foreground antialiased">
      <DotGrid />

      <main className="relative z-10 flex flex-1 flex-col items-center justify-center px-6 py-20 text-center">
        <p
          className="pointer-events-none select-none text-[clamp(5.5rem,22vw,11rem)] font-bold leading-none tracking-tighter text-foreground/[0.05] dark:text-foreground/[0.07]"
          aria-hidden
        >
          {title}
        </p>

        <div className="-mt-[clamp(3.5rem,11vw,6.5rem)] max-w-md">
          <h1 className="text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
            Page not found
          </h1>
          <p className="mt-3 text-base leading-relaxed text-foreground-muted">{description}</p>

          <Link
            to="/"
            className="mt-8 inline-flex items-center justify-center rounded-md bg-brand px-5 py-2.5 text-sm font-medium text-brand-contrast transition hover:bg-brand-hover"
          >
            Back to home
          </Link>
        </div>
      </main>

      {showDevStack && (
        <pre className="relative z-10 mx-auto mb-8 max-w-3xl overflow-x-auto rounded-lg border border-border bg-surface-raised/80 p-4 text-xs text-foreground-muted backdrop-blur-sm">
          <code>{showDevStack}</code>
        </pre>
      )}
    </div>
  );
}

function DotGrid() {
  return (
    <div
      className="pointer-events-none absolute inset-0 opacity-[0.35] dark:opacity-[0.15]"
      style={{
        backgroundImage:
          "radial-gradient(circle, color-mix(in srgb, var(--color-border-subtle) 80%, transparent) 1px, transparent 1px)",
        backgroundSize: "28px 28px",
      }}
      aria-hidden
    />
  );
}
