type AlertTone = "warning" | "error" | "info";

const toneClasses: Record<AlertTone, string> = {
  warning:
    "border-amber-300 bg-amber-50 text-amber-800 dark:border-amber-500/40 dark:bg-amber-500/10 dark:text-amber-200",
  error:
    "border-red-300 bg-red-50 text-red-800 dark:border-red-500/40 dark:bg-red-500/10 dark:text-red-200",
  info:
    "border-border bg-surface-overlay text-foreground dark:border-border dark:bg-surface-overlay dark:text-foreground",
};

export function Alert({
  children,
  tone = "warning",
  className = "",
}: {
  children: React.ReactNode;
  tone?: AlertTone;
  className?: string;
}) {
  return (
    <div
      role="alert"
      className={`rounded-md border px-3 py-2.5 text-sm ${toneClasses[tone]} ${className}`.trim()}
    >
      {children}
    </div>
  );
}
