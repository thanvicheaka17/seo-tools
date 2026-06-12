import { Link, NavLink } from "react-router";
import { getApiBase } from "~/lib/config";

export function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="relative min-h-full bg-slate-950 font-sans text-slate-100 antialiased">
      <div className="pointer-events-none fixed inset-0 overflow-hidden">
        <div className="absolute -left-40 top-0 h-96 w-96 rounded-full bg-indigo-600/10 blur-3xl" />
        <div className="absolute -right-40 top-1/3 h-96 w-96 rounded-full bg-violet-600/10 blur-3xl" />
      </div>

      <div className="relative mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <header className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-4">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-indigo-600 shadow-lg shadow-indigo-600/20">
              <LinkIcon />
            </div>
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-white">UrlShortener</h1>
              <p className="mt-0.5 text-sm text-slate-400">Short links, click stats, and QR codes</p>
            </div>
          </div>
          <nav className="flex flex-wrap gap-2">
            <NavLink
              to="/"
              end
              className={({ isActive }) =>
                navClass(isActive)
              }
            >
              Links
            </NavLink>
            <NavLink
              to="/qr"
              className={({ isActive }) =>
                navClass(isActive)
              }
            >
              QR Codes
            </NavLink>
            <a
              href={`${getApiBase()}/docs`}
              target="_blank"
              rel="noreferrer"
              className={navClass(false)}
            >
              API Docs
            </a>
          </nav>
        </header>
        {children}
      </div>
    </div>
  );
}

function navClass(isActive: boolean) {
  return `inline-flex items-center gap-2 rounded-lg border px-4 py-2 text-sm font-medium transition ${
    isActive
      ? "border-indigo-500/50 bg-indigo-600/20 text-indigo-200"
      : "border-slate-700 bg-slate-800/60 text-slate-200 hover:border-slate-600 hover:bg-slate-800"
  }`;
}

function LinkIcon() {
  return (
    <svg className="h-6 w-6 text-white" fill="none" viewBox="0 0 24 24" strokeWidth="1.5" stroke="currentColor">
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M13.19 8.688a4.5 4.5 0 0 1 1.242 7.244l-4.5 4.5a4.5 4.5 0 0 1-6.364-6.364l1.757-1.757m13.35-.622 1.757-1.757a4.5 4.5 0 0 0-6.364-6.364l-4.5 4.5a4.5 4.5 0 0 0 1.242 7.244"
      />
    </svg>
  );
}
