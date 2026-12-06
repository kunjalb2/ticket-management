import type { ReactNode } from "react";
import { EmptyState, type EmptyStateProps } from "./EmptyState";

export interface Column<T> {
  key: string;
  header: ReactNode;
  render: (row: T) => ReactNode;
  align?: "left" | "center" | "right";
  className?: string;
}

export interface DataTableProps<T> {
  columns: Column<T>[];
  rows: T[];
  rowAction?: (row: T) => ReactNode;
  emptyState?: EmptyStateProps;
  className?: string;
  keyExtractor?: (row: T, index: number) => string | number;
}

export function DataTable<T extends Record<string, any>>({
  columns,
  rows,
  rowAction,
  emptyState,
  className = "",
  keyExtractor = (r, i) => r.id ?? i,
}: DataTableProps<T>) {
  if (rows.length === 0) {
    if (emptyState) {
      return <EmptyState {...emptyState} className={className} />;
    }
    return (
      <div className={`p-8 text-center text-sm text-gray-500 ${className}`}>
        No data found
      </div>
    );
  }

  return (
    <div
      className={`overflow-x-auto rounded-lg border border-gray-200 bg-white shadow-xs ${className}`}
    >
      <table className="w-full text-left text-sm">
        <thead className="hidden md:table-header-group sticky top-0 z-10 border-b border-gray-200 bg-gray-50/95 backdrop-blur-xs text-xs uppercase text-gray-500">
          <tr>
            {columns.map((col) => (
              <th
                key={col.key}
                className={`px-4 py-3 font-semibold ${
                  col.align === "right"
                    ? "text-right"
                    : col.align === "center"
                    ? "text-center"
                    : "text-left"
                } ${col.className ?? ""}`}
              >
                {col.header}
              </th>
            ))}
            {rowAction && (
              <th className="px-4 py-3 text-right font-semibold">Actions</th>
            )}
          </tr>
        </thead>
        <tbody className="block md:table-row-group divide-y divide-gray-100 md:divide-y">
          {rows.map((row, idx) => {
            const key = keyExtractor(row, idx);
            return (
              <tr
                key={key}
                data-testid="datatable-mobile-card"
                className="block md:table-row p-4 md:p-0 space-y-2 md:space-y-0 hover:bg-gray-50/75 transition-colors"
              >
                {columns.map((col) => (
                  <td
                    key={col.key}
                    className={`flex items-center justify-between md:table-cell px-2 py-1 md:px-4 md:py-3 ${
                      col.align === "right"
                        ? "md:text-right"
                        : col.align === "center"
                        ? "md:text-center"
                        : "md:text-left"
                    } ${col.className ?? ""}`}
                  >
                    <span className="text-xs font-semibold text-gray-500 md:hidden">
                      {col.header}
                    </span>
                    <div>{col.render(row)}</div>
                  </td>
                ))}
                {rowAction && (
                  <td className="flex justify-end pt-2 border-t border-gray-100 md:border-0 md:pt-0 md:table-cell md:px-4 md:py-3 md:text-right">
                    {rowAction(row)}
                  </td>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export default DataTable;
