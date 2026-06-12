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
        <h1 className="text-2xl font-bold tracking-tight text-white">{title}</h1>
        {description && <p className="mt-1.5 max-w-2xl text-sm text-slate-400">{description}</p>}
      </div>
      <div className="flex shrink-0 items-center gap-2">
        {actions}
        {onRefresh && (
          <Button
            variant="secondary"
            size="md"
            onClick={onRefresh}
            disabled={loading}
          >
            <ToolIcon name="refresh" className="h-4 w-4" />
            {loading ? "Refreshing..." : "Refresh"}
          </Button>
        )}
      </div>
    </div>
  );
}
