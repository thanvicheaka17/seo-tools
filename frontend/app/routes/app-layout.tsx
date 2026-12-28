import { Outlet } from "react-router";
import { AppHeader } from "~/components/app-shell";

/** Shared by all app pages, so the header stays in place between them. */
export default function AppLayout() {
  return (
    <div className="relative min-h-dvh bg-surface font-sans text-foreground antialiased">
      <AppHeader />
      <Outlet />
    </div>
  );
}
