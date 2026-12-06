import { useState, type ReactNode } from "react";
import { Filter, ChevronDown, ChevronUp, X } from "lucide-react";
import { Button } from "./Button";

export interface FilterBarProps {
  activeCount: number;
  onClearAll: () => void;
  children: ReactNode;
  className?: string;
  defaultExpanded?: boolean;
}

export function FilterBar({
  activeCount,
  onClearAll,
  children,
  className = "",
  defaultExpanded = true,
}: FilterBarProps) {
  const [expanded, setExpanded] = useState(defaultExpanded);

  return (
    <div
      className={`rounded-lg border border-gray-200 bg-white p-4 shadow-xs ${className}`}
      aria-label="Filter Controls"
    >
      <div className="flex items-center justify-between">
        <button
          type="button"
          onClick={() => setExpanded((prev) => !prev)}
          className="flex items-center gap-2 text-sm font-semibold text-gray-800 hover:text-gray-900 cursor-pointer"
          aria-expanded={expanded}
        >
          <Filter className="h-4 w-4 text-gray-500" aria-hidden="true" />
          <span>Filters</span>
          {activeCount > 0 && (
            <span className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-blue-100 text-xs font-bold text-blue-700">
              {activeCount}
            </span>
          )}
          {expanded ? (
            <ChevronUp className="h-4 w-4 text-gray-400" aria-hidden="true" />
          ) : (
            <ChevronDown className="h-4 w-4 text-gray-400" aria-hidden="true" />
          )}
        </button>

        {activeCount > 0 && (
          <Button
            size="sm"
            variant="secondary"
            onClick={onClearAll}
            className="text-xs"
          >
            <X className="h-3.5 w-3.5 text-gray-400" aria-hidden="true" />
            <span>Clear all</span>
          </Button>
        )}
      </div>

      {expanded && <div className="mt-4 border-t border-gray-100 pt-3">{children}</div>}
    </div>
  );
}

export default FilterBar;
