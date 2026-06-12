import { useState } from "react";
import { Link, NavLink } from "react-router";
import { useAuth } from "~/lib/auth-context";
import { getApiBase } from "~/lib/config";
import { TOOL_CATEGORIES, TOOLS, type ToolDefinition } from "~/lib/tools";
import { Button } from "./ui/button";
import { ToolIcon } from "./ui/icons";

interface AppShellProps {
  children: React.ReactNode;
  title?: string;
  description?: string;
}

export function AppShell({ children, title, description }: AppShellProps) {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { user, logout, subscription, canAccessTool } = useAuth();

  const grouped = TOOLS.reduce<Record<string, ToolDefinition[]>>((acc, tool) => {
    if (tool.adminOnly && user?.role !== "super_admin") return acc;
    const key = tool.category;
    if (!acc[key]) acc[key] = [];
    acc[key].push(tool);
    return acc;
  }, {});

  return (
    <div className="relative min-h-full bg-slate-950 font-sans text-slate-100 antialiased">
      <Background />

      {sidebarOpen && (
        <button
          type="button"
          aria-label="Close menu"
          className="fixed inset-0 z-40 bg-slate-950/60 backdrop-blur-sm lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-[var(--sidebar-width)] flex-col border-r border-slate-800/80 bg-slate-950/95 backdrop-blur-xl transition-transform duration-200 lg:translate-x-0 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-16 items-center gap-3 border-b border-slate-800/80 px-5">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-indigo-600 shadow-lg shadow-indigo-600/25">
            <ToolIcon name="logo" className="h-5 w-5 text-white" />
          </div>
          <div className="min-w-0">
            <Link to="/" className="block truncate text-sm font-bold text-white" onClick={() => setSidebarOpen(false)}>
              SEO Toolkit
            </Link>
            <p className="truncate text-xs text-slate-500">All-in-one SEO utilities</p>
          </div>
          <button
            type="button"
            aria-label="Close sidebar"
            className="ml-auto rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 lg:hidden"
            onClick={() => setSidebarOpen(false)}
          >
            <ToolIcon name="close" className="h-5 w-5" />
          </button>
        </div>

        <nav className="sidebar-scroll flex-1 overflow-y-auto px-3 py-4">
          {Object.entries(grouped).map(([category, tools]) => (
            <div key={category} className="mb-6">
              <p className="mb-2 px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                {TOOL_CATEGORIES[category as keyof typeof TOOL_CATEGORIES]}
              </p>
              <ul className="space-y-0.5">
                {tools.map((tool) => (
                  <SidebarItem
                    key={tool.id}
                    tool={tool}
                    locked={tool.status === "active" && !tool.adminOnly && !canAccessTool(tool.id)}
                    onNavigate={() => setSidebarOpen(false)}
                  />
                ))}
              </ul>
            </div>
          ))}
        </nav>

        <div className="border-t border-slate-800/80 p-3 space-y-1">
          {user && (
            <div className="mb-2 rounded-lg border border-slate-800/80 bg-slate-900/50 px-3 py-2.5">
              <p className="truncate text-xs text-slate-500">Signed in as</p>
              <p className="truncate text-sm font-medium text-slate-200">{user.email}</p>
              {user.role === "super_admin" && (
                <span className="mt-1 inline-block rounded-md bg-amber-500/15 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-amber-400 ring-1 ring-inset ring-amber-500/30">
                  Super Admin
                </span>
              )}
              {subscription && user.role !== "super_admin" && (
                <Link
                  to="/pricing"
                  className="mt-2 block truncate text-xs text-indigo-400 hover:text-indigo-300"
                >
                  {subscription.planName} plan · Manage
                </Link>
              )}
              <Button
                variant="ghost"
                size="sm"
                className="mt-2 w-full justify-start px-0 text-slate-400 hover:text-slate-200"
                onClick={() => void logout()}
              >
                Sign out
              </Button>
            </div>
          )}
          <a
            href={`${getApiBase()}/docs`}
            target="_blank"
            rel="noreferrer"
            className="flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium text-slate-400 transition hover:bg-slate-800/60 hover:text-slate-200"
          >
            <ToolIcon name="external" className="h-4 w-4" />
            API Docs
          </a>
        </div>
      </aside>

      <div className="lg:pl-[var(--sidebar-width)]">
        <header className="sticky top-0 z-30 flex h-16 items-center gap-4 border-b border-slate-800/80 bg-slate-950/80 px-4 backdrop-blur-xl sm:px-6 lg:px-8">
          <button
            type="button"
            aria-label="Open menu"
            className="rounded-lg p-2 text-slate-400 hover:bg-slate-800 lg:hidden"
            onClick={() => setSidebarOpen(true)}
          >
            <ToolIcon name="menu" className="h-5 w-5" />
          </button>
          {title && (
            <div className="min-w-0 lg:hidden">
              <p className="truncate text-sm font-semibold text-white">{title}</p>
              {description && (
                <p className="truncate text-xs text-slate-500">{description}</p>
              )}
            </div>
          )}
        </header>

        <main className="mx-auto px-4 py-8 sm:px-6 lg:px-8">
          {children}
        </main>
      </div>
    </div>
  );
}

function SidebarItem({
  tool,
  locked,
  onNavigate,
}: {
  tool: ToolDefinition;
  locked?: boolean;
  onNavigate: () => void;
}) {
  const isComingSoon = tool.status === "coming-soon";

  if (isComingSoon) {
    return (
      <li>
        <div
          className="flex cursor-not-allowed items-center gap-3 rounded-lg px-3 py-2.5 opacity-50"
          title="Coming soon"
        >
          <ToolIcon name={tool.icon} className="h-4 w-4 text-slate-500" />
          <span className="flex-1 truncate text-sm text-slate-500">{tool.name}</span>
          <span className="shrink-0 rounded-md bg-slate-800 px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wide text-slate-500">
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
          className="flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium text-slate-500 transition hover:bg-slate-800/60 hover:text-slate-300"
          title="Upgrade to Pro"
        >
          <ToolIcon name={tool.icon} className="h-4 w-4 opacity-60" />
          <span className="flex-1 truncate">{tool.name}</span>
          <span className="shrink-0 rounded-md bg-indigo-500/15 px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wide text-indigo-400">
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
        end={tool.path === "/"}
        onClick={onNavigate}
        className={({ isActive }) =>
          `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${
            isActive
              ? "bg-indigo-600/15 text-indigo-300 ring-1 ring-inset ring-indigo-500/30"
              : "text-slate-400 hover:bg-slate-800/60 hover:text-slate-200"
          }`
        }
      >
        <ToolIcon name={tool.icon} className="h-4 w-4" />
        <span className="truncate">{tool.name}</span>
      </NavLink>
    </li>
  );
}

function Background() {
  return (
    <div className="pointer-events-none fixed inset-0 overflow-hidden">
      <div className="absolute -left-40 top-0 h-[28rem] w-[28rem] rounded-full bg-indigo-600/8 blur-3xl" />
      <div className="absolute -right-40 top-1/4 h-[28rem] w-[28rem] rounded-full bg-violet-600/8 blur-3xl" />
      <div className="absolute bottom-0 left-1/3 h-64 w-64 rounded-full bg-cyan-600/5 blur-3xl" />
    </div>
  );
}
