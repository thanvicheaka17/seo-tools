import { Button } from "./button";
import { ToolIcon } from "./icons";

interface PageHeaderProps {
  title: string;
  description?: string;
  loading?: boolean;
  onRefresh?: () => void;
  actions?: React.ReactNode;
}

export function PageHeader({
  title,
  description,
  loading,
  onRefresh,
  actions,
}: PageHeaderProps) {
  return (
    <div className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-foreground">{title}</h1>
        {description && (
          <p className="mt-1.5 max-w-2xl text-sm text-foreground-muted">{description}</p>
        )}
      </div>
      {(actions || onRefresh) && (
        <div className="flex shrink-0 items-center gap-2">
          {actions}
        </div>
      )}
    </div>
  );
}
