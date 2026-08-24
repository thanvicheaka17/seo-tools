interface CardProps {
  children: React.ReactNode;
  className?: string;
  padding?: "sm" | "md" | "none";
}

const paddingClasses = {
  none: "",
  sm: "p-4",
  md: "p-5 sm:p-6",
};

export function Card({ children, className = "", padding = "md" }: CardProps) {
  return (
    <div
      className={`rounded-lg border border-border bg-surface-raised ${paddingClasses[padding]} ${className}`}
    >
      {children}
    </div>
  );
}

export function CardHeader({
  title,
  description,
  action,
}: {
  title?: string;
  description?: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="mb-6 flex items-start justify-between gap-4">
      <div>
        <h2 className="text-base font-semibold text-foreground">{title}</h2>
        {description && <p className="mt-1 text-sm text-foreground-muted">{description}</p>}
      </div>
      {action}
    </div>
  );
}

export function StatCard({ label, value }: { label: string; value: string | number }) {
  return (
    <Card padding="md">
      <span className="text-xs font-semibold uppercase tracking-wider text-foreground-subtle">{label}</span>
      <p className="mt-3 text-3xl font-bold tracking-tight text-foreground">{value}</p>
    </Card>
  );
}
