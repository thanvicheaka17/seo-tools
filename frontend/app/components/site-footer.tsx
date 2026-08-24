import { Link } from "react-router";
import { getApiBase } from "~/lib/config";
import { ToolIcon } from "./ui/icons";

const PRODUCT_LINKS = [
  { to: "/link-shortener", label: "Link Shortener" },
  { to: "/qr", label: "QR Codes" },
  { to: "/clone", label: "Website Clone" },
  { to: "/cloaking", label: "Cloaking Checker" },
  { to: "/amp", label: "AMP Checker" },
];

const COMPANY_LINKS = [
  { to: "/pricing", label: "Pricing" },
  { to: "/login", label: "Sign in" },
  { to: "/register", label: "Get started" },
];

export function SiteFooter() {
  const year = new Date().getFullYear();

  return (
    <footer className="border-t border-border bg-surface">
      <div className="mx-auto max-w-8xl px-4 py-14 sm:px-6 lg:px-8">
        <div className="grid gap-10 sm:grid-cols-2 lg:grid-cols-4 lg:gap-8">
          <div className="sm:col-span-2 lg:col-span-1">
            <Link to="/" className="inline-flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-md bg-brand">
                <ToolIcon name="logo" className="h-4 w-4 text-brand-contrast" />
              </div>
              <span className="text-sm font-semibold tracking-tight text-foreground">
                SEO Toolkit
              </span>
            </Link>
            <p className="mt-4 max-w-xs text-sm leading-relaxed text-foreground-muted">
              Practical SEO tools for marketers and operators — links, codes, clones, and
              technical checks in one workspace.
            </p>
          </div>

          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-foreground-subtle">
              Product
            </p>
            <ul className="mt-4 space-y-2.5">
              {PRODUCT_LINKS.map((link) => (
                <li key={link.to}>
                  <Link
                    to={link.to}
                    className="text-sm text-foreground-muted transition hover:text-foreground"
                  >
                    {link.label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-foreground-subtle">
              Account
            </p>
            <ul className="mt-4 space-y-2.5">
              {COMPANY_LINKS.map((link) => (
                <li key={link.to}>
                  <Link
                    to={link.to}
                    className="text-sm text-foreground-muted transition hover:text-foreground"
                  >
                    {link.label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-foreground-subtle">
              Resources
            </p>
            <ul className="mt-4 space-y-2.5">
              <li>
                <a
                  href={`${getApiBase()}/docs`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 text-sm text-foreground-muted transition hover:text-foreground"
                >
                  API Docs
                  <ToolIcon name="external" className="h-3.5 w-3.5" />
                </a>
              </li>
              <li>
                <Link
                  to="/pricing"
                  className="text-sm text-foreground-muted transition hover:text-foreground"
                >
                  Plans & billing
                </Link>
              </li>
            </ul>
          </div>
        </div>
      </div>

      <div className="relative w-full border-t border-border bg-surface-overlay dark:bg-surface-muted">
        <div className="mx-auto flex w-full max-w-8xl flex-col gap-2 px-4 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
          <p className="text-xs text-foreground-subtle">
            © {year} SEO Toolkit. All rights reserved.
          </p>
          <p className="text-xs text-foreground-subtle">
            Built for teams who ship SEO work every week.
          </p>
        </div>
      </div>
    </footer>
  );
}
