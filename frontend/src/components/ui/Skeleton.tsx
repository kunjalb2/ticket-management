import type { HTMLAttributes } from "react";

export interface SkeletonProps extends HTMLAttributes<HTMLDivElement> {
  className?: string;
}

export function Skeleton({ className = "", ...rest }: SkeletonProps) {
  return (
    <div
      className={`animate-pulse rounded bg-gray-200 ${className}`}
      aria-hidden="true"
      {...rest}
    />
  );
}

export interface SkeletonTableProps {
  rows?: number;
  columns?: number;
  className?: string;
}

export function SkeletonTable({
  rows = 5,
  columns = 4,
  className = "",
}: SkeletonTableProps) {
  return (
    <div
      role="status"
      aria-busy="true"
      aria-label="Loading table data"
      className={`w-full overflow-hidden rounded-lg border border-gray-200 bg-white ${className}`}
    >
      <table className="w-full text-left text-sm">
        <thead className="border-b border-gray-200 bg-gray-50/75">
          <tr>
            {Array.from({ length: columns }).map((_, cIdx) => (
              <th key={cIdx} className="px-4 py-3">
                <Skeleton className="h-4 w-20" />
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-100">
          {Array.from({ length: rows }).map((_, rIdx) => (
            <tr key={rIdx}>
              {Array.from({ length: columns }).map((_, cIdx) => (
                <td key={cIdx} className="px-4 py-3">
                  <Skeleton className="h-4 w-full max-w-[120px]" />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export interface SkeletonCardsProps {
  count?: number;
  className?: string;
}

export function SkeletonCards({
  count = 3,
  className = "grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3",
}: SkeletonCardsProps) {
  return (
    <div
      role="status"
      aria-busy="true"
      aria-label="Loading cards"
      className={className}
    >
      {Array.from({ length: count }).map((_, idx) => (
        <div
          key={idx}
          data-testid="skeleton-card"
          className="rounded-lg border border-gray-200 bg-white p-4 shadow-xs"
        >
          <div className="flex items-center justify-between">
            <Skeleton className="h-4 w-24" />
            <Skeleton className="h-4 w-4 rounded-full" />
          </div>
          <Skeleton className="mt-4 h-7 w-16" />
          <Skeleton className="mt-2 h-3 w-32" />
        </div>
      ))}
    </div>
  );
}

export default Skeleton;
