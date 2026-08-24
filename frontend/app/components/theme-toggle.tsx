import { useTheme } from "./theme-provider";
import { ToolIcon } from "./ui/icons";

export function ThemeToggle({ className = "" }: { className?: string }) {
  const { theme, toggleTheme } = useTheme();

  return (
    <button
      type="button"
      onClick={toggleTheme}
      aria-label={theme === "light" ? "Switch to dark mode" : "Switch to light mode"}
      title={theme === "light" ? "Dark mode" : "Light mode"}
      className={`inline-flex items-center justify-center rounded-md border border-border bg-surface-raised p-1.5 text-foreground-muted transition hover:bg-surface-overlay hover:text-foreground ${className}`}
    >
      {theme === "light" ? (
        <ToolIcon name="moon" className="h-4 w-4" />
      ) : (
        <ToolIcon name="sun" className="h-4 w-4" />
      )}
    </button>
  );
}
