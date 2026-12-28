import type { ReactNode } from "react";
import { Card } from "./card";

/** A grey block that stands in for content. Set its size with `className`. */
export function Skeleton({ className = "" }: { className?: string }) {
  return (
    <span
      aria-hidden
      className={`block animate-pulse rounded-md bg-surface-muted motion-reduce:animate-none dark:bg-white/10 ${className}`}
    />
  );
}

/** Wraps the skeletons of one area. Screen readers hear `label` instead of the blocks. */
export function SkeletonArea({
  label,
  className = "",
  children,
}: {
  label: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <div role="status" className={className}>
      <span className="sr-only">{label}</span>
      {children}
    </div>
  );
}

function times(count: number, render: (index: number) => ReactNode) {
  return Array.from({ length: count }, (_, index) => render(index));
}

/** The filter box and card grid of the short link and QR code pages. */
export function CardGridSkeleton({ label, withImage }: { label: string; withImage?: boolean }) {
  return (
    <SkeletonArea label={label} className="mb-6">
      <div className="mb-6 flex justify-end gap-2">
        <Skeleton className="h-9 w-40 sm:w-52" />
        <Skeleton className="h-9 w-14" />
      </div>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 md:grid-cols-3 2xl:grid-cols-4">
        {times(6, (card) => (
          <Card key={card} padding="sm">
            {withImage && (
              <div className="mb-3 flex justify-center rounded-lg border border-border bg-surface-overlay p-3">
                <Skeleton className="h-32 w-32" />
              </div>
            )}
            <div className="mb-3 flex justify-between">
              <Skeleton className="h-6 w-16" />
              <Skeleton className="h-6 w-16" />
            </div>
            {!withImage && <Skeleton className="mb-3 h-4 w-20" />}
            <Skeleton className="mb-4 h-4 w-4/5" />
            <div className="mb-4 grid grid-cols-2 gap-2">
              <Skeleton className="h-14" />
              <Skeleton className="h-14" />
            </div>
            <div className="flex gap-1.5 border-t border-border pt-3">
              <Skeleton className="h-6 w-16" />
              <Skeleton className="h-6 w-14" />
            </div>
          </Card>
        ))}
      </div>
    </SkeletonArea>
  );
}

export function UserTableSkeleton() {
  return (
    <SkeletonArea label="Loading users" className="mb-6">
      <Card padding="none" className="overflow-hidden">
        <div className="flex gap-2 px-4 py-4 sm:justify-end sm:px-5">
          <Skeleton className="h-9 w-40 sm:w-52" />
          <Skeleton className="h-9 w-14" />
        </div>
        <div className="h-10 border-t border-border bg-surface-inset" />
        {times(5, (row) => (
          <div key={row} className="flex items-center gap-6 border-t border-border px-5 py-4">
            <div className="flex flex-1 items-center gap-3">
              <Skeleton className="h-9 w-9 shrink-0 rounded-full!" />
              <Skeleton className="h-4 w-full max-w-48" />
            </div>
            <Skeleton className="hidden h-5 w-20 sm:block" />
            <Skeleton className="hidden h-4 w-20 md:block" />
            <Skeleton className="h-5 w-16" />
            <Skeleton className="hidden h-6 w-40 md:block" />
          </div>
        ))}
      </Card>
    </SkeletonArea>
  );
}

export function LinkDetailsSkeleton() {
  return (
    <SkeletonArea label="Loading link details" className="space-y-6">
      <div className="mb-8 flex flex-col gap-4 sm:flex-row sm:justify-between">
        <Skeleton className="h-8 w-40" />
        <div className="flex gap-2">
          <Skeleton className="h-8 w-24" />
          <Skeleton className="h-8 w-20" />
        </div>
      </div>
      <div className="grid gap-x-8 gap-y-3 sm:grid-cols-2">
        {times(4, (item) => (
          <div key={item} className="space-y-2 py-0.5">
            <Skeleton className="h-3.5 w-20" />
            <Skeleton className="h-4 w-3/5" />
          </div>
        ))}
      </div>
      <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-5">
        {times(5, (card) => (
          <Card key={card}>
            <Skeleton className="h-4 w-20" />
            <Skeleton className="mt-3 h-9 w-14" />
          </Card>
        ))}
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        {times(2, (chart) => (
          <Card key={chart} padding="sm">
            <Skeleton className="mb-4 h-4 w-48 max-w-full" />
            <Skeleton className="h-40" />
          </Card>
        ))}
      </div>
      <Card>
        <Skeleton className="mb-4 h-4 w-32" />
        <Skeleton className="mx-auto aspect-[960/418] max-w-4xl" />
      </Card>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {times(3, (list) => (
          <Card key={list} padding="sm" className="space-y-4">
            <Skeleton className="h-4 w-24" />
            {times(4, (row) => (
              <Skeleton key={row} className="h-4" />
            ))}
          </Card>
        ))}
      </div>
    </SkeletonArea>
  );
}

export function PlansSkeleton() {
  return (
    <SkeletonArea
      label="Loading plans"
      className="mx-auto grid max-w-3xl gap-6 md:grid-cols-2"
    >
      {times(2, (plan) => (
        <div key={plan} className="rounded-2xl border border-border bg-surface-raised p-8">
          <Skeleton className="h-6 w-16" />
          <Skeleton className="mt-3 h-4 w-48 max-w-full" />
          <Skeleton className="mt-7 h-11 w-28" />
          <Skeleton className="my-6 h-9" />
          <div className="space-y-4">
            {times(5, (feature) => (
              <Skeleton key={feature} className="h-4 w-4/5" />
            ))}
          </div>
        </div>
      ))}
    </SkeletonArea>
  );
}
