export function EmptyState({ message }: { message: string }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-surface-inset px-6 py-12 text-center">
      <p className="text-sm text-foreground-muted">{message}</p>
    </div>
  );
}
