type ButtonVariant = "primary" | "secondary" | "ghost" | "danger" | "danger-soft";
type ButtonSize = "sm" | "md" | "lg";

const variantClasses: Record<ButtonVariant, string> = {
  primary:
    "border-transparent bg-brand text-brand-contrast hover:bg-brand-hover disabled:hover:bg-brand",
  secondary:
    "border-border bg-surface-raised text-foreground hover:bg-surface-overlay dark:bg-transparent dark:hover:bg-surface-overlay",
  ghost:
    "border-transparent bg-transparent text-foreground-muted hover:bg-surface-overlay hover:text-foreground",
  danger:
    "border-red-500/40 bg-red-600 text-white hover:bg-red-500 disabled:hover:bg-red-600",
  "danger-soft":
    "border-red-300 bg-red-50 text-red-600 hover:bg-red-100 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-400 dark:hover:bg-red-500/20",
};

const sizeClasses: Record<ButtonSize, string> = {
  sm: "px-2.5 py-1 text-xs",
  md: "px-3.5 py-1.5 text-sm",
  lg: "px-4 py-2 text-sm font-medium",
};

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
}

export function Button({
  variant = "secondary",
  size = "md",
  className = "",
  children,
  ...props
}: ButtonProps) {
  return (
    <button
      type="button"
      className={`inline-flex items-center justify-center gap-2 rounded-md border font-medium transition disabled:cursor-not-allowed disabled:opacity-60 ${variantClasses[variant]} ${sizeClasses[size]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}
