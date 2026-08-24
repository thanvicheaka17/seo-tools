import { Link } from "react-router";
import { ToolIcon } from "./ui/icons";

function BrowserChrome({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="overflow-hidden rounded-xl border border-border bg-surface-raised shadow-lg dark:shadow-black/40">
      <div className="flex items-center gap-2 border-b border-border bg-surface-overlay px-3 py-2.5">
        <span className="h-2.5 w-2.5 rounded-full bg-rose-400/80" />
        <span className="h-2.5 w-2.5 rounded-full bg-amber-400/80" />
        <span className="h-2.5 w-2.5 rounded-full bg-emerald-400/80" />
        <div className="ml-2 flex min-w-0 flex-1 items-center rounded-md border border-border bg-surface px-2.5 py-1">
          <span className="truncate font-mono text-[11px] text-foreground-subtle">{title}</span>
        </div>
      </div>
      <div className="bg-surface p-4 sm:p-5">{children}</div>
    </div>
  );
}

function LinkShortenerMock() {
  return (
    <BrowserChrome title="seo.toolkit/link-shortener">
      <div className="space-y-4">
        <div className="flex flex-wrap items-end gap-2">
          <div className="min-w-0 flex-1">
            <p className="mb-1.5 text-[10px] font-medium uppercase tracking-wide text-foreground-subtle">
              Destination URL
            </p>
            <div className="rounded-md border border-border bg-surface-raised px-3 py-2 font-mono text-xs text-foreground-muted">
              https://campaign.example.com/spring-launch
            </div>
          </div>
          <div className="rounded-md bg-brand px-3 py-2 text-xs font-medium text-brand-contrast">
            Shorten
          </div>
        </div>
        <div className="grid grid-cols-3 gap-2">
          {[
            { label: "Clicks", value: "12.4k", tone: "text-sky-600 dark:text-sky-400" },
            { label: "Countries", value: "38", tone: "text-amber-600 dark:text-amber-400" },
            { label: "Links", value: "86", tone: "text-emerald-600 dark:text-emerald-400" },
          ].map((stat) => (
            <div key={stat.label} className="rounded-lg border border-border bg-surface-raised p-3">
              <p className="text-[10px] uppercase tracking-wide text-foreground-subtle">{stat.label}</p>
              <p className={`mt-1 text-lg font-semibold tracking-tight ${stat.tone}`}>{stat.value}</p>
            </div>
          ))}
        </div>
        <div className="overflow-hidden rounded-lg border border-border">
          <div className="flex items-center justify-between border-b border-border bg-surface-overlay px-3 py-2 text-[11px] text-foreground-subtle">
            <span>Recent short links</span>
            <span>Last 7 days</span>
          </div>
          {[
            { code: "spr24", clicks: "4,102" },
            { code: "qr-ad", clicks: "2,881" },
            { code: "news", clicks: "1,540" },
          ].map((row) => (
            <div
              key={row.code}
              className="flex items-center justify-between border-b border-border px-3 py-2.5 last:border-b-0"
            >
              <span className="font-mono text-xs text-sky-600 dark:text-sky-400">/r/{row.code}</span>
              <span className="text-xs text-foreground-muted">{row.clicks} clicks</span>
            </div>
          ))}
        </div>
      </div>
    </BrowserChrome>
  );
}

function QrMock() {
  return (
    <BrowserChrome title="seo.toolkit/qr">
      <div className="grid gap-4 sm:grid-cols-[1fr_auto]">
        <div className="space-y-3">
          <div>
            <p className="mb-1.5 text-[10px] font-medium uppercase tracking-wide text-foreground-subtle">
              Content
            </p>
            <div className="rounded-md border border-border bg-surface-raised px-3 py-2 text-xs text-foreground-muted">
              https://seo.toolkit/r/booth-a
            </div>
          </div>
          <div className="flex gap-2">
            {["#0a0a0a", "#0ea5e9", "#10b981", "#f59e0b"].map((color) => (
              <span
                key={color}
                className="h-7 w-7 rounded-md border border-border"
                style={{ backgroundColor: color }}
              />
            ))}
          </div>
          <p className="text-xs leading-relaxed text-foreground-muted">
            Brand colors, live preview, and download-ready PNGs for print or packaging.
          </p>
        </div>
        <div className="mx-auto flex h-36 w-36 items-center justify-center rounded-xl border border-border bg-white p-3 dark:bg-neutral-100">
          <svg viewBox="0 0 80 80" className="h-full w-full" aria-hidden>
            <rect x="4" y="4" width="28" height="28" fill="#0a0a0a" />
            <rect x="10" y="10" width="16" height="16" fill="#fff" />
            <rect x="14" y="14" width="8" height="8" fill="#0a0a0a" />
            <rect x="48" y="4" width="28" height="28" fill="#0a0a0a" />
            <rect x="54" y="10" width="16" height="16" fill="#fff" />
            <rect x="58" y="14" width="8" height="8" fill="#0a0a0a" />
            <rect x="4" y="48" width="28" height="28" fill="#0a0a0a" />
            <rect x="10" y="54" width="16" height="16" fill="#fff" />
            <rect x="14" y="58" width="8" height="8" fill="#0a0a0a" />
            <rect x="40" y="40" width="8" height="8" fill="#0a0a0a" />
            <rect x="52" y="40" width="8" height="8" fill="#0a0a0a" />
            <rect x="64" y="40" width="8" height="8" fill="#0a0a0a" />
            <rect x="40" y="52" width="8" height="8" fill="#0a0a0a" />
            <rect x="52" y="52" width="20" height="8" fill="#0a0a0a" />
            <rect x="40" y="64" width="8" height="8" fill="#0a0a0a" />
            <rect x="56" y="64" width="16" height="8" fill="#0a0a0a" />
          </svg>
        </div>
      </div>
    </BrowserChrome>
  );
}

function CloakingMock() {
  return (
    <BrowserChrome title="seo.toolkit/cloaking">
      <div className="space-y-3">
        <div className="rounded-md border border-border bg-surface-raised px-3 py-2 font-mono text-xs text-foreground-muted">
          https://example.com/landing
        </div>
        <div className="grid gap-2 sm:grid-cols-3">
          {[
            { label: "Googlebot", status: "Match", ok: true },
            { label: "User + JS", status: "Diff", ok: false },
            { label: "Referrer", status: "Match", ok: true },
          ].map((row) => (
            <div key={row.label} className="rounded-lg border border-border bg-surface-raised p-3">
              <p className="text-[10px] uppercase tracking-wide text-foreground-subtle">{row.label}</p>
              <p
                className={`mt-1 text-sm font-semibold ${
                  row.ok
                    ? "text-emerald-600 dark:text-emerald-400"
                    : "text-rose-600 dark:text-rose-400"
                }`}
              >
                {row.status}
              </p>
            </div>
          ))}
        </div>
        <div className="rounded-lg border border-dashed border-border bg-surface-overlay/60 px-3 py-3 text-xs leading-relaxed text-foreground-muted">
          Compare bot, browser, and referrer views side by side — catch cloaking signals before they
          become a ranking problem.
        </div>
      </div>
    </BrowserChrome>
  );
}

const SHOWCASES = [
  {
    eyebrow: "Link Shortener",
    title: "Track every click without leaving the toolkit",
    body: "Create short URLs, watch geo performance, and keep campaign links organized in one dashboard — ready for ads, email, and partner shares.",
    accent: "text-sky-600 dark:text-sky-400",
    cta: { to: "/link-shortener", label: "Open Link Shortener" },
    icon: "link" as const,
    visual: <LinkShortenerMock />,
  },
  {
    eyebrow: "QR Codes",
    title: "Generate on-brand codes for offline moments",
    body: "Design QR codes with your colors, preview instantly, and export assets for booths, packaging, and print — connected back to the same short links.",
    accent: "text-amber-600 dark:text-amber-400",
    cta: { to: "/qr", label: "Open QR Codes" },
    icon: "qr" as const,
    visual: <QrMock />,
    reverse: true,
  },
  {
    eyebrow: "Cloaking Checker",
    title: "See what bots and users actually get",
    body: "Run cloaking checks across crawlers, JavaScript clients, and referrers so technical SEO issues surface early — with clear match and diff signals.",
    accent: "text-emerald-600 dark:text-emerald-400",
    cta: { to: "/cloaking", label: "Open Cloaking Checker" },
    icon: "search" as const,
    visual: <CloakingMock />,
  },
];

export function ToolShowcase({
  isAuthed,
  Reveal,
}: {
  isAuthed: boolean;
  Reveal: React.ComponentType<{ children: React.ReactNode; delay?: number; className?: string }>;
}) {
  return (
    <section className="border-b border-border bg-surface-raised">
      <div className="mx-auto max-w-8xl px-4 py-20 sm:px-6 lg:px-8 lg:py-24">
        <Reveal>
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-wider text-sky-600 dark:text-sky-400">
              Inside the product
            </p>
            <h2 className="mt-3 text-3xl font-semibold tracking-tight text-foreground sm:text-4xl">
              A closer look at{" "}
              <span className="text-sky-600 dark:text-sky-400">the tools in action</span>
            </h2>
            <p className="mt-4 text-base leading-relaxed text-foreground-muted">
              Real workflows for links, QR codes, and technical checks — shown as they appear in the
              workspace.
            </p>
          </div>
        </Reveal>

        <div className="mt-16 space-y-20">
          {SHOWCASES.map((item, index) => {
            const href = isAuthed ? item.cta.to : "/login";
            return (
              <Reveal key={item.eyebrow} delay={index * 40}>
                <div
                  className={`grid items-center gap-10 lg:grid-cols-2 lg:gap-14 ${
                    item.reverse ? "lg:[&>*:first-child]:order-2" : ""
                  }`}
                >
                  <div>
                    <div className="mb-4 flex items-center gap-2">
                      <span className="flex h-8 w-8 items-center justify-center rounded-md border border-border bg-surface text-foreground">
                        <ToolIcon name={item.icon} className="h-4 w-4" />
                      </span>
                      <p className={`text-xs font-semibold uppercase tracking-wider ${item.accent}`}>
                        {item.eyebrow}
                      </p>
                    </div>
                    <h3 className="text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
                      {item.title}
                    </h3>
                    <p className="mt-4 text-sm leading-relaxed text-foreground-muted sm:text-base">
                      {item.body}
                    </p>
                    <Link
                      to={href}
                      className="mt-6 inline-flex items-center gap-1.5 text-sm font-medium text-foreground transition hover:text-foreground-muted"
                    >
                      {isAuthed ? item.cta.label : "Sign in to try it"}
                      <span aria-hidden>→</span>
                    </Link>
                  </div>
                  <div className="landing-showcase-frame">{item.visual}</div>
                </div>
              </Reveal>
            );
          })}
        </div>
      </div>
    </section>
  );
}
