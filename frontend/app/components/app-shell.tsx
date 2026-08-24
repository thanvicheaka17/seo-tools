import { useEffect, useMemo, useState } from "react";
import { Link, NavLink, useLocation } from "react-router";
import { useAuth } from "~/lib/auth-context";
import { getApiBase } from "~/lib/config";
import { TOOL_CATEGORIES, TOOLS } from "~/lib/tools";
import type { ToolDefinition } from "~/lib/types";
import { ThemeToggle } from "./theme-toggle";
import { Dropdown, DropdownPanel } from "./ui/dropdown";
import { ToolIcon } from "./ui/icons";

interface AppShellProps {
  children: React.ReactNode;
  title?: string;
  description?: string;
  /** Edge-to-edge main (landing pages). Inner sections manage their own max-width. */
  fullBleed?: boolean;
}

type OpenMenu = string | "user" | "mobile" | null;

export function AppShell({ children, fullBleed = false }: AppShellProps) {
  const [openMenu, setOpenMenu] = useState<OpenMenu>(null);
  const { user, logout, subscription, canAccessTool } = useAuth();
  const location = useLocation();

  useEffect(() => {
    setOpenMenu(null);
  }, [location.pathname]);

  useEffect(() => {
    if (openMenu !== "mobile") return;

    const scrollY = window.scrollY;
    const { body, documentElement } = document;
    const previous = {
      bodyOverflow: body.style.overflow,
      bodyPosition: body.style.position,
      bodyTop: body.style.top,
      bodyWidth: body.style.width,
      htmlOverflow: documentElement.style.overflow,
    };

    body.style.overflow = "hidden";
    body.style.position = "fixed";
    body.style.top = `-${scrollY}px`;
    body.style.width = "100%";
    documentElement.style.overflow = "hidden";

    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape") setOpenMenu(null);
    }
    function preventTouch(event: TouchEvent) {
      const target = event.target as HTMLElement | null;
      if (target?.closest("[data-mobile-drawer-scroll]")) return;
      event.preventDefault();
    }

    document.addEventListener("keydown", handleEscape);
    document.addEventListener("touchmove", preventTouch, { passive: false });

    return () => {
      body.style.overflow = previous.bodyOverflow;
      body.style.position = previous.bodyPosition;
      body.style.top = previous.bodyTop;
      body.style.width = previous.bodyWidth;
      documentElement.style.overflow = previous.htmlOverflow;
      document.removeEventListener("keydown", handleEscape);
      document.removeEventListener("touchmove", preventTouch);
      window.scrollTo(0, scrollY);
    };
  }, [openMenu]);

  const navTools = useMemo(
    () => TOOLS.filter((tool) => !tool.adminOnly || user?.role === "super_admin"),
    [user?.role],
  );

  const grouped = useMemo(() => {
    const entries: [string, ToolDefinition[]][] = [];
    for (const category of Object.keys(TOOL_CATEGORIES)) {
      const tools = navTools.filter((tool) => tool.category === category);
      if (tools.length) entries.push([category, tools]);
    }
    return entries;
  }, [navTools]);

  const currentTool = navTools.find(
    (tool) => location.pathname !== "/" && location.pathname.startsWith(tool.path),
  );

  function closeMenus() {
    setOpenMenu(null);
  }

  const userInitial = user?.email?.charAt(0).toUpperCase() ?? "?";

  return (
    <div className="relative min-h-dvh bg-surface font-sans text-foreground antialiased">
      <header className="fixed inset-x-0 top-0 z-50 border-b border-border bg-surface-raised/95 backdrop-blur-md dark:bg-surface/95">
        <div className="mx-auto flex h-14 max-w-8xl items-center gap-2 px-4 sm:px-6 lg:px-8">
          <Link to="/" className="mr-1 flex shrink-0 items-center gap-2.5 sm:mr-3">
            <div className="flex h-8 w-8 items-center justify-center rounded-md bg-brand">
              <ToolIcon name="logo" className="h-4 w-4 text-brand-contrast" />
            </div>
            <span className="hidden text-sm font-semibold tracking-tight text-foreground sm:inline">
              SEO Toolkit
            </span>
          </Link>

          {/* Desktop: one dropdown per category */}
          <nav className="hidden min-w-0 flex-1 items-center gap-0.5 lg:flex">
            {grouped.map(([category, tools]) => {
              const label = TOOL_CATEGORIES[category as keyof typeof TOOL_CATEGORIES];
              const hasActive = tools.some((tool) => tool.id === currentTool?.id);
              const isOpen = openMenu === category;

              return (
                <Dropdown
                  key={category}
                  open={isOpen}
                  onOpenChange={(open) => setOpenMenu(open ? category : null)}
                  openOnHover
                  trigger={
                    <button
                      type="button"
                      className={`flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-sm font-medium transition ${
                        isOpen || hasActive
                          ? "bg-surface-overlay text-foreground"
                          : "text-foreground-muted hover:bg-surface-overlay hover:text-foreground"
                      }`}
                    >
                      <span className="max-w-[9.5rem] truncate">{label}</span>
                      <ToolIcon
                        name="chevron"
                        className={`h-3.5 w-3.5 shrink-0 transition ${isOpen ? "rotate-180" : ""}`}
                      />
                    </button>
                  }
                >
                  <DropdownPanel className="w-64 py-1.5">
                    <ul className="space-y-0.5 px-1.5">
                      {tools.map((tool) => (
                        <ToolMenuItem
                          key={tool.id}
                          tool={tool}
                          locked={
                            Boolean(user) &&
                            tool.status === "active" &&
                            !tool.adminOnly &&
                            !canAccessTool(tool.id)
                          }
                          active={currentTool?.id === tool.id}
                          onNavigate={closeMenus}
                        />
                      ))}
                    </ul>
                  </DropdownPanel>
                </Dropdown>
              );
            })}
          </nav>

          <div className="ml-auto flex shrink-0 items-center gap-1.5">
            <Link
              to="/pricing"
              className="hidden rounded-md px-2.5 py-1.5 text-sm font-medium text-foreground-muted transition hover:bg-surface-overlay hover:text-foreground lg:inline-flex"
            >
              Pricing
            </Link>

            <ThemeToggle />

            {!user ? (
              <div className="hidden items-center gap-1.5 sm:flex">
                <Link
                  to="/login"
                  className="rounded-md px-2.5 py-1.5 text-sm font-medium text-foreground-muted transition hover:bg-surface-overlay hover:text-foreground"
                >
                  Sign in
                </Link>
                <Link
                  to="/register"
                  className="rounded-md bg-brand px-3 py-1.5 text-sm font-medium text-brand-contrast transition hover:bg-brand-hover"
                >
                  Get started
                </Link>
              </div>
            ) : (
              <div className="hidden sm:block">
                <Dropdown
                  open={openMenu === "user"}
                  onOpenChange={(open) => setOpenMenu(open ? "user" : null)}
                  align="right"
                  trigger={
                    <button
                      type="button"
                      className="flex items-center gap-2 rounded-md px-1.5 py-1 text-sm transition hover:bg-surface-overlay"
                    >
                      <span className="flex h-7 w-7 items-center justify-center rounded-full bg-brand text-xs font-semibold text-brand-contrast">
                        {userInitial}
                      </span>
                      <span className="hidden max-w-[120px] truncate text-foreground-muted lg:inline">
                        {user.email}
                      </span>
                      <ToolIcon
                        name="chevron"
                        className={`h-3.5 w-3.5 text-foreground-subtle transition ${openMenu === "user" ? "rotate-180" : ""}`}
                      />
                    </button>
                  }
                >
                  <DropdownPanel className="w-64 py-2">
                    <div className="border-b border-border px-4 pb-3">
                      <p className="truncate text-sm font-medium text-foreground">{user.email}</p>
                      {user.role === "super_admin" && (
                        <span className="mt-1.5 inline-block rounded-md bg-amber-50 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-amber-700 ring-1 ring-inset ring-amber-200 dark:bg-amber-500/15 dark:text-amber-400 dark:ring-amber-500/30">
                          Super Admin
                        </span>
                      )}
                      {subscription && user.role !== "super_admin" && (
                        <p className="mt-1 text-xs text-foreground-subtle">
                          {subscription.planName} plan
                        </p>
                      )}
                    </div>
                    <div className="py-1">
                      {subscription && user.role !== "super_admin" && (
                        <Link
                          to="/pricing"
                          onClick={closeMenus}
                          className="block px-4 py-2.5 text-sm text-foreground-muted transition hover:bg-surface-overlay hover:text-foreground"
                        >
                          Manage subscription
                        </Link>
                      )}
                      <button
                        type="button"
                        className="flex w-full items-center px-4 py-2.5 text-left text-sm text-foreground-muted transition hover:bg-surface-overlay hover:text-foreground"
                        onClick={() => {
                          closeMenus();
                          void logout();
                        }}
                      >
                        Sign out
                      </button>
                    </div>
                  </DropdownPanel>
                </Dropdown>
              </div>
            )}

            <button
              type="button"
              aria-label="Open menu"
              aria-expanded={openMenu === "mobile"}
              className="rounded-md border border-border p-1.5 text-foreground-muted hover:bg-surface-overlay lg:hidden"
              onClick={() => setOpenMenu("mobile")}
            >
              <ToolIcon name="menu" className="h-5 w-5" />
            </button>
          </div>
        </div>
      </header>

      {/* Mobile sidebar drawer (from the right) */}
      {openMenu === "mobile" && (
        <div className="fixed inset-0 z-[80] lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
          <button
            type="button"
            aria-label="Close menu"
            className="mobile-drawer-backdrop absolute inset-0 bg-black/40 backdrop-blur-md"
            onClick={closeMenus}
          />
          <aside className="mobile-drawer-panel absolute inset-y-0 right-0 flex w-[min(100vw-3rem,20rem)] flex-col border-l border-border bg-surface-raised/95 shadow-2xl backdrop-blur-sm">
            <div className="flex h-14 shrink-0 items-center justify-between border-b border-border px-4">
              <Link to="/" onClick={closeMenus} className="flex items-center gap-2.5">
                <div className="flex h-8 w-8 items-center justify-center rounded-md bg-brand">
                  <ToolIcon name="logo" className="h-4 w-4 text-brand-contrast" />
                </div>
                <span className="text-sm font-semibold tracking-tight text-foreground">
                  SEO Toolkit
                </span>
              </Link>
              <button
                type="button"
                aria-label="Close menu"
                className="rounded-md border border-border p-1.5 text-foreground-muted hover:bg-surface-overlay"
                onClick={closeMenus}
              >
                <ToolIcon name="close" className="h-5 w-5" />
              </button>
            </div>

            <nav data-mobile-drawer-scroll className="flex-1 overflow-y-auto overscroll-contain px-3 py-4">
              <div className="space-y-5">
                {grouped.map(([category, tools]) => (
                  <div key={category}>
                    <p className="mb-1.5 px-2.5 text-[11px] font-medium uppercase tracking-wider text-foreground-subtle">
                      {TOOL_CATEGORIES[category as keyof typeof TOOL_CATEGORIES]}
                    </p>
                    <ul className="space-y-0.5">
                      {tools.map((tool) => (
                        <ToolMenuItem
                          key={tool.id}
                          tool={tool}
                          locked={
                            Boolean(user) &&
                            tool.status === "active" &&
                            !tool.adminOnly &&
                            !canAccessTool(tool.id)
                          }
                          active={currentTool?.id === tool.id}
                          onNavigate={closeMenus}
                          mobile
                        />
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            </nav>

            <div className="shrink-0 space-y-0.5 border-t border-border px-3 py-3">
              <Link
                to="/pricing"
                onClick={closeMenus}
                className="block rounded-md px-3 py-2.5 text-sm font-medium text-foreground-muted hover:bg-surface-overlay hover:text-foreground"
              >
                Pricing
              </Link>
              {user ? (
                <>
                  <p className="truncate px-3 py-2 text-xs text-foreground-subtle">{user.email}</p>
                  <a
                    href={`${getApiBase()}/docs`}
                    target="_blank"
                    rel="noreferrer"
                    className="flex items-center gap-2 rounded-md px-3 py-2.5 text-sm text-foreground-muted hover:bg-surface-overlay"
                    onClick={closeMenus}
                  >
                    <ToolIcon name="external" className="h-4 w-4" />
                    API Docs
                  </a>
                  <button
                    type="button"
                    className="flex w-full items-center rounded-md px-3 py-2.5 text-sm text-foreground-muted hover:bg-surface-overlay"
                    onClick={() => {
                      closeMenus();
                      void logout();
                    }}
                  >
                    Sign out
                  </button>
                </>
              ) : (
                <>
                  <Link
                    to="/login"
                    onClick={closeMenus}
                    className="block rounded-md px-3 py-2.5 text-sm font-medium text-foreground-muted hover:bg-surface-overlay hover:text-foreground"
                  >
                    Sign in
                  </Link>
                  <Link
                    to="/register"
                    onClick={closeMenus}
                    className="block rounded-md px-3 py-2.5 text-sm font-medium text-foreground hover:bg-surface-overlay"
                  >
                    Get started
                  </Link>
                </>
              )}
            </div>
          </aside>
        </div>
      )}

      <main
        className={
          fullBleed
            ? "w-full pt-14"
            : "mx-auto max-w-8xl px-4 pb-8 pt-[5.5rem] sm:px-6 lg:px-8"
        }
      >
        {children}
      </main>
    </div>
  );
}

function ToolMenuItem({
  tool,
  locked,
  active,
  onNavigate,
  mobile,
}: {
  tool: ToolDefinition;
  locked?: boolean;
  active?: boolean;
  onNavigate: () => void;
  mobile?: boolean;
}) {
  const baseClass = mobile
    ? "flex items-center gap-3 rounded-md px-3 py-2.5 text-sm font-medium transition"
    : "flex items-center gap-2.5 rounded-md px-2.5 py-2 text-sm transition";

  if (tool.status === "coming-soon") {
    return (
      <li>
        <div className={`${baseClass} cursor-not-allowed opacity-45`} title="Coming soon">
          <ToolIcon name={tool.icon} className="h-4 w-4 shrink-0 text-foreground-subtle" />
          <span className="min-w-0 flex-1 truncate text-foreground-subtle">{tool.name}</span>
          <span className="shrink-0 text-[10px] font-medium uppercase text-foreground-subtle">
            Soon
          </span>
        </div>
      </li>
    );
  }

  if (locked) {
    return (
      <li>
        <Link
          to="/pricing"
          onClick={onNavigate}
          title="Upgrade to Pro"
          className={`${baseClass} text-foreground-muted hover:bg-surface-overlay hover:text-foreground`}
        >
          <ToolIcon name={tool.icon} className="h-4 w-4 shrink-0 opacity-60" />
          <span className="min-w-0 flex-1 truncate">{tool.name}</span>
          <span className="shrink-0 rounded bg-foreground px-1.5 py-0.5 text-[10px] font-semibold uppercase text-brand-contrast">
            Pro
          </span>
        </Link>
      </li>
    );
  }

  return (
    <li>
      <NavLink
        to={tool.path}
        onClick={onNavigate}
        className={({ isActive }) =>
          `${baseClass} ${
            isActive || active
              ? "bg-surface-overlay font-medium text-foreground"
              : "text-foreground-muted hover:bg-surface-overlay hover:text-foreground"
          }`
        }
      >
        <ToolIcon name={tool.icon} className="h-4 w-4 shrink-0" />
        <span className="min-w-0 flex-1 truncate">{tool.name}</span>
      </NavLink>
    </li>
  );
}
