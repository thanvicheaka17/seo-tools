import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import type { Route } from "./+types/home";
import { AppShell } from "~/components/app-shell";
import { SiteFooter } from "~/components/site-footer";
import { ToolShowcase } from "~/components/tool-showcase";
import { ToolIcon } from "~/components/ui/icons";
import { useAuth } from "~/lib/auth-context";
import { TOOL_CATEGORIES, TOOLS } from "~/lib/tools";
import type { ToolDefinition } from "~/lib/types";

export function meta({ }: Route.MetaArgs) {
  return [
    { title: "SEO Toolkit — Practical SEO tools in one workspace" },
    {
      name: "description",
      content:
        "SEO Toolkit is a focused suite for link shortening, QR codes, site cloning, AMP validation, and cloaking checks — built for marketers and operators.",
    },
  ];
}

const CATEGORY_THEME: Record<
  string,
  { accent: string; soft: string; ring: string; mark: string }
> = {
  links: {
    accent: "text-foreground-muted",
    soft: "bg-surface-overlay border-border",
    ring: "hover:border-border-subtle hover:bg-surface-overlay",
    mark: "bg-sky-500/70",
  },
  codes: {
    accent: "text-foreground-muted",
    soft: "bg-surface-overlay border-border",
    ring: "hover:border-border-subtle hover:bg-surface-overlay",
    mark: "bg-amber-500/70",
  },
  analysis: {
    accent: "text-foreground-muted",
    soft: "bg-surface-overlay border-border",
    ring: "hover:border-border-subtle hover:bg-surface-overlay",
    mark: "bg-emerald-500/70",
  },
  content: {
    accent: "text-foreground-muted",
    soft: "bg-surface-overlay border-border",
    ring: "hover:border-border-subtle hover:bg-surface-overlay",
    mark: "bg-rose-500/60",
  },
};

const PILLARS = [
  {
    title: "Campaign links, measured",
    body: "Shorten URLs, track clicks, and see where traffic comes from without bolting on a separate analytics stack.",
    icon: "link" as const,
  },
  {
    title: "Shareable codes, on brand",
    body: "Generate QR codes for print, packaging, and offline campaigns — then keep scans connected to the same workspace.",
    icon: "qr" as const,
  },
  {
    title: "Technical checks, closer",
    body: "Validate AMP, inspect cloaking signals, and clone pages for review when speed matters more than another browser tab.",
    icon: "amp" as const,
  },
];

const USE_CASES = [
  {
    title: "Performance marketers",
    body: "Spin up tracked short links and QR codes for launches, then review geo click patterns without leaving the toolkit.",
  },
  {
    title: "SEO specialists",
    body: "Validate AMP pages, catch cloaking mismatches, and pull static clones when you need a clean offline review copy.",
  },
  {
    title: "Growth operators",
    body: "Keep distribution and verification in one account so freelancers, agencies, and in-house teams share the same workflow.",
  },
];

const STEPS = [
  {
    step: "01",
    title: "Create your workspace",
    body: "Sign up and land in a clean dashboard where every SEO tool shares the same account and billing.",
  },
  {
    step: "02",
    title: "Pick the job to do",
    body: "Open link shortener, QR, clone, AMP, or cloaking from the header menus — grouped by what they are for.",
  },
  {
    step: "03",
    title: "Ship and iterate",
    body: "Run the workflow, review results, and come back to the same place next time instead of hunting for scattered apps.",
  },
];

const STATS = [
  { value: "5+", label: "Active SEO tools" },
  { value: "1", label: "Shared workspace" },
  { value: "∞", label: "Campaigns you can run" },
];

function useInView<T extends HTMLElement>(once = true) {
  const ref = useRef<T | null>(null);
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setVisible(true);
          if (once) observer.disconnect();
        } else if (!once) {
          setVisible(false);
        }
      },
      { threshold: 0.12, rootMargin: "0px 0px -8% 0px" },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, [once]);

  return { ref, visible };
}

function Reveal({
  children,
  className = "",
  delay = 0,
}: {
  children: ReactNode;
  className?: string;
  delay?: number;
}) {
  const { ref, visible } = useInView<HTMLDivElement>();
  return (
    <div
      ref={ref}
      className={`landing-scroll ${visible ? "is-visible" : ""} ${className}`}
      style={{ transitionDelay: `${delay}ms` }}
    >
      {children}
    </div>
  );
}

export default function Home() {
  const { user } = useAuth();
  const publicTools = TOOLS.filter((tool) => !tool.adminOnly);
  const activeCount = publicTools.filter((tool) => tool.status === "active").length;
  const primaryCta = user ? "/link-shortener" : "/register";
  const primaryLabel = user ? "Open tools" : "Start free";

  const grouped = Object.keys(TOOL_CATEGORIES).reduce<
    { category: string; label: string; tools: ToolDefinition[] }[]
  >((acc, category) => {
    const tools = publicTools.filter((tool) => tool.category === category);
    if (tools.length) {
      acc.push({
        category,
        label: TOOL_CATEGORIES[category as keyof typeof TOOL_CATEGORIES],
        tools,
      });
    }
    return acc;
  }, []);

  return (
    <AppShell fullBleed>
      <div className="overflow-x-hidden">
        {/* Hero */}
        <section className="relative overflow-hidden border-b border-border">
          <div className="landing-grid pointer-events-none absolute inset-0" aria-hidden />
          <div className="pointer-events-none absolute inset-0 overflow-hidden" aria-hidden>
            <div className="landing-orb landing-orb-a absolute -left-24 top-10 h-72 w-72 rounded-full bg-sky-500/10 blur-3xl" />
            <div className="landing-orb landing-orb-b absolute -right-16 top-24 h-72 w-72 rounded-full bg-foreground/[0.04] blur-3xl" />
          </div>

          <div className="relative mx-auto max-w-8xl px-4 pb-14 pt-10 sm:px-6 sm:pb-16 sm:pt-12 lg:px-8 lg:pb-20 lg:pt-14">
            <p className="landing-reveal text-sm font-semibold tracking-tight text-foreground">
              SEO Toolkit
            </p>
            <h1 className="landing-reveal landing-reveal-delay-1 mt-4 max-w-4xl text-4xl font-semibold tracking-tight text-foreground sm:text-5xl lg:text-[3.25rem] lg:leading-[1.1]">
              The SEO workspace for{" "}
              <span className="text-sky-600 dark:text-sky-400">links</span>,{" "}
              <span className="text-amber-600 dark:text-amber-400">codes</span>, and{" "}
              <span className="text-emerald-600 dark:text-emerald-400">technical checks</span>.
            </h1>
            <p className="landing-reveal landing-reveal-delay-2 mt-5 max-w-2xl text-base leading-relaxed text-foreground-muted sm:text-lg">
              Short links, QR codes, page clones, AMP checks, and cloaking analysis — gathered in
              one workspace so campaigns move faster and technical reviews stay close at hand.
            </p>
            <div className="landing-reveal landing-reveal-delay-3 mt-8 flex flex-wrap items-center gap-3">
              <Link
                to={primaryCta}
                className="inline-flex items-center justify-center rounded-md bg-brand px-5 py-2.5 text-sm font-medium text-brand-contrast transition hover:bg-brand-hover"
              >
                {primaryLabel}
              </Link>
              <Link
                to="/#tools"
                className="inline-flex items-center justify-center rounded-md border border-border bg-surface-raised/80 px-5 py-2.5 text-sm font-medium text-foreground backdrop-blur transition hover:bg-surface-overlay"
              >
                Explore tools
              </Link>
              <Link
                to="/pricing"
                className="inline-flex items-center justify-center rounded-md border border-border bg-surface-raised/80 px-5 py-2.5 text-sm font-medium text-foreground backdrop-blur transition hover:bg-surface-overlay"
              >
                See plans
              </Link>
            </div>
            <div className="landing-reveal landing-reveal-delay-4 mt-8 flex flex-wrap gap-2">
              {["Links", "QR", "Clone", "AMP", "Cloaking"].map((tag) => (
                <span
                  key={tag}
                  className="rounded-md border border-border bg-surface-raised/70 px-2.5 py-1 text-xs font-medium text-foreground-muted backdrop-blur"
                >
                  {tag}
                </span>
              ))}
            </div>
            <p className="landing-reveal landing-reveal-delay-4 mt-5 text-sm text-foreground-subtle">
              {activeCount} tools live now · More SEO utilities on the roadmap
            </p>
          </div>
        </section>

        {/* Stats ribbon */}
        <section className="border-b border-border bg-surface-raised">
          <div className="mx-auto grid max-w-8xl gap-6 px-4 py-10 sm:grid-cols-3 sm:px-6 lg:px-8">
            {STATS.map((stat, i) => (
              <Reveal key={stat.label} delay={i * 80}>
                <div className="text-center sm:text-left">
                  <p className="text-3xl font-semibold tracking-tight text-foreground">{stat.value}</p>
                  <p className="mt-1 text-sm text-foreground-muted">{stat.label}</p>
                </div>
              </Reveal>
            ))}
          </div>
        </section>

        {/* Pillars */}
        <section className="border-b border-border">
          <div className="mx-auto max-w-8xl px-4 py-20 sm:px-6 lg:px-8 lg:py-24">
            <Reveal>
              <div className="max-w-2xl">
                <p className="text-xs font-semibold uppercase tracking-wider text-sky-600 dark:text-sky-400">
                  Why teams switch
                </p>
                <h2 className="mt-3 text-3xl font-semibold tracking-tight text-foreground sm:text-4xl">
                  Built around the work{" "}
                  <span className="text-sky-600 dark:text-sky-400">SEO teams</span> actually do
                </h2>
                <p className="mt-4 text-base leading-relaxed text-foreground-muted">
                  Not a bloated platform. A focused toolkit for distribution, creative assets, and
                  technical verification — designed to feel fast the first time you open it.
                </p>
              </div>
            </Reveal>
            <div className="mt-14 grid gap-5 md:grid-cols-3">
              {PILLARS.map((item, i) => (
                <Reveal key={item.title} delay={i * 100}>
                  <div className="group h-full rounded-xl border border-border bg-surface-raised p-6 transition duration-300 hover:border-border-subtle hover:bg-surface-overlay/40">
                    <div className="flex h-11 w-11 items-center justify-center rounded-lg border border-border bg-surface-overlay text-foreground">
                      <ToolIcon name={item.icon} className="h-5 w-5" />
                    </div>
                    <h3 className="mt-5 text-base font-semibold tracking-tight text-foreground">
                      {item.title}
                    </h3>
                    <p className="mt-2 text-sm leading-relaxed text-foreground-muted">{item.body}</p>
                  </div>
                </Reveal>
              ))}
            </div>
          </div>
        </section>

        <ToolShowcase isAuthed={Boolean(user)} Reveal={Reveal} />

        {/* Use cases */}
        <section className="border-b border-border">
          <div className="mx-auto max-w-8xl px-4 py-20 sm:px-6 lg:px-8 lg:py-24">
            <Reveal>
              <div className="max-w-2xl">
                <p className="text-xs font-semibold uppercase tracking-wider text-amber-600 dark:text-amber-400">
                  Who it’s for
                </p>
                <h2 className="mt-3 text-3xl font-semibold tracking-tight text-foreground sm:text-4xl">
                  One toolkit,{" "}
                  <span className="text-amber-600 dark:text-amber-400">many SEO rhythms</span>
                </h2>
                <p className="mt-4 text-base leading-relaxed text-foreground-muted">
                  Whether you launch weekly creatives or audit technical pages, SEO Toolkit keeps
                  the everyday jobs in reach.
                </p>
              </div>
            </Reveal>
            <div className="mt-12 grid gap-5 lg:grid-cols-3">
              {USE_CASES.map((item, i) => (
                <Reveal key={item.title} delay={i * 90}>
                  <article className="rounded-xl border border-border bg-surface p-6">
                    <h3 className="text-base font-semibold tracking-tight text-foreground">
                      {item.title}
                    </h3>
                    <p className="mt-3 text-sm leading-relaxed text-foreground-muted">{item.body}</p>
                  </article>
                </Reveal>
              ))}
            </div>
          </div>
        </section>

        {/* Tools */}
        <section id="tools" className="border-b border-border">
          <div className="mx-auto max-w-8xl px-4 py-20 sm:px-6 lg:px-8 lg:py-24">
            <Reveal>
              <div className="max-w-2xl">
                <p className="text-xs font-semibold uppercase tracking-wider text-emerald-600 dark:text-emerald-400">
                  Product
                </p>
                <h2 className="mt-3 text-3xl font-semibold tracking-tight text-foreground sm:text-4xl">
                  Tools organized{" "}
                  <span className="text-emerald-600 dark:text-emerald-400">the way you think</span>
                </h2>
                <p className="mt-4 text-base leading-relaxed text-foreground-muted">
                  Browse by category below, or use the header menus to jump straight into a tool.
                </p>
              </div>
            </Reveal>

            <div className="mt-14 space-y-14">
              {grouped.map(({ category, label, tools }, groupIndex) => {
                const theme = CATEGORY_THEME[category] ?? CATEGORY_THEME.content;
                return (
                  <Reveal key={category} delay={groupIndex * 60}>
                    <div>
                      <div className="mb-4 flex items-center gap-3">
                        <span className={`h-2 w-2 rounded-sm ${theme.mark}`} aria-hidden />
                        <h3 className="text-xs font-semibold uppercase tracking-wider text-foreground-subtle">
                          {label}
                        </h3>
                      </div>
                      <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
                        {tools.map((tool, toolIndex) => {
                          const isSoon = tool.status === "coming-soon";
                          const href = isSoon ? undefined : user ? tool.path : "/login";
                          const inner = (
                            <>
                              <div
                                className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border ${theme.soft} text-foreground`}
                              >
                                <ToolIcon name={tool.icon} className="h-4 w-4" />
                              </div>
                              <div className="min-w-0 flex-1">
                                <div className="flex items-center gap-2">
                                  <p className="truncate text-sm font-medium text-foreground">
                                    {tool.name}
                                  </p>
                                  {isSoon && (
                                    <span className="rounded bg-surface-overlay px-1.5 py-0.5 text-[10px] font-medium uppercase text-foreground-subtle">
                                      Soon
                                    </span>
                                  )}
                                </div>
                                <p className="mt-1 line-clamp-2 text-sm text-foreground-muted">
                                  {tool.description}
                                </p>
                              </div>
                            </>
                          );

                          if (!href) {
                            return (
                              <li
                                key={tool.id}
                                className="flex items-start gap-3 rounded-xl border border-border bg-surface-raised/60 p-4 opacity-55"
                                style={{ transitionDelay: `${toolIndex * 40}ms` }}
                              >
                                {inner}
                              </li>
                            );
                          }

                          return (
                            <li key={tool.id}>
                              <Link
                                to={href}
                                className={`flex items-start gap-3 rounded-xl border border-border bg-surface-raised p-4 transition duration-300 ${theme.ring}`}
                              >
                                {inner}
                              </Link>
                            </li>
                          );
                        })}
                      </ul>
                    </div>
                  </Reveal>
                );
              })}
            </div>
          </div>
        </section>

        {/* Steps */}
        <section className="border-b border-border bg-surface-raised">
          <div className="mx-auto max-w-8xl px-4 py-20 sm:px-6 lg:px-8 lg:py-24">
            <Reveal>
              <div className="max-w-2xl">
                <p className="text-xs font-semibold uppercase tracking-wider text-rose-600 dark:text-rose-400">
                  How it works
                </p>
                <h2 className="mt-3 text-3xl font-semibold tracking-tight text-foreground sm:text-4xl">
                  From signup to{" "}
                  <span className="text-rose-600 dark:text-rose-400">first result</span> in minutes
                </h2>
                <p className="mt-4 text-base leading-relaxed text-foreground-muted">
                  The product stays out of the way. You create an account, choose a tool, and get
                  back to the campaign or audit in front of you.
                </p>
              </div>
            </Reveal>
            <ol className="mt-14 grid gap-5 sm:grid-cols-3">
              {STEPS.map((item, i) => (
                <Reveal key={item.step} delay={i * 100}>
                  <li className="h-full rounded-xl border border-border bg-surface p-6">
                    <p className="font-mono text-sm font-semibold tracking-wider text-foreground-subtle">
                      {item.step}
                    </p>
                    <h3 className="mt-3 text-base font-semibold tracking-tight text-foreground">
                      {item.title}
                    </h3>
                    <p className="mt-2 text-sm leading-relaxed text-foreground-muted">{item.body}</p>
                  </li>
                </Reveal>
              ))}
            </ol>
          </div>
        </section>

        {/* Closing CTA */}
        <section className="relative overflow-hidden border-b border-border">
          <div className="landing-cta-glow pointer-events-none absolute inset-0" aria-hidden />
          <div className="relative mx-auto max-w-8xl px-4 py-20 sm:px-6 lg:px-8 lg:py-24">
            <Reveal>
              <h2 className="max-w-2xl text-3xl font-semibold tracking-tight text-foreground sm:text-4xl">
                Ready to run SEO from{" "}
                <span className="text-sky-600 dark:text-sky-400">one place</span>?
              </h2>
              <p className="mt-4 max-w-xl text-base leading-relaxed text-foreground-muted">
                Create an account, open a tool, and keep campaigns, codes, and technical checks in
                one calm workspace.
              </p>
              <div className="mt-9 flex flex-wrap gap-3">
                <Link
                  to={primaryCta}
                  className="inline-flex items-center justify-center rounded-md bg-brand px-5 py-2.5 text-sm font-medium text-brand-contrast transition hover:bg-brand-hover"
                >
                  {primaryLabel}
                </Link>
                {!user && (
                  <Link
                    to="/login"
                    className="inline-flex items-center justify-center rounded-md border border-border bg-surface-raised px-5 py-2.5 text-sm font-medium text-foreground transition hover:bg-surface-overlay"
                  >
                    Sign in
                  </Link>
                )}
                <Link
                  to="/pricing"
                  className="inline-flex items-center justify-center rounded-md px-5 py-2.5 text-sm font-medium text-foreground-muted transition hover:text-foreground"
                >
                  Compare plans
                </Link>
              </div>
            </Reveal>
          </div>
        </section>

        <SiteFooter />
      </div>
    </AppShell>
  );
}
