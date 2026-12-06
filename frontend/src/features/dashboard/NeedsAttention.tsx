import { Link } from "react-router-dom";
import { AlertCircle, ArrowRight, CheckCircle2 } from "lucide-react";
import { formatCount } from "../../lib/format";

export interface AttentionItem {
  id: string;
  label: string;
  count: number;
  description?: string;
  href?: string;
  variant?: "danger" | "warning" | "info";
}

export interface NeedsAttentionProps {
  items: AttentionItem[];
  className?: string;
}

export function NeedsAttention({ items, className = "" }: NeedsAttentionProps) {
  const activeItems = items.filter((item) => item.count > 0);

  return (
    <section
      aria-label="Needs Attention"
      className={`rounded-lg border border-amber-200 bg-amber-50/70 p-4 shadow-sm ${className}`}
    >
      <div className="flex items-center gap-2 font-semibold text-amber-900">
        <AlertCircle className="h-5 w-5 text-amber-600" aria-hidden="true" />
        <h3>Needs Attention</h3>
      </div>

      {activeItems.length === 0 ? (
        <div className="mt-2 flex items-center gap-2 text-sm text-gray-600">
          <CheckCircle2 className="h-4 w-4 text-green-600" aria-hidden="true" />
          <span>All clear — nothing currently requires your attention.</span>
        </div>
      ) : (
        <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
          {activeItems.map((item) => {
            const content = (
              <div
                key={item.id}
                className="flex items-center justify-between rounded-md border border-amber-300 bg-white p-3 shadow-xs transition hover:border-amber-400"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-amber-100 text-xs font-bold text-amber-800">
                      {formatCount(item.count)}
                    </span>
                    <span className="text-sm font-medium text-gray-900">
                      {item.label}
                    </span>
                  </div>
                  {item.description && (
                    <p className="mt-0.5 text-xs text-gray-500">
                      {item.description}
                    </p>
                  )}
                </div>
                {item.href && (
                  <ArrowRight
                    className="h-4 w-4 text-gray-400"
                    aria-hidden="true"
                  />
                )}
              </div>
            );

            return item.href ? (
              <Link key={item.id} to={item.href} className="block">
                {content}
              </Link>
            ) : (
              <div key={item.id}>{content}</div>
            );
          })}
        </div>
      )}
    </section>
  );
}

export default NeedsAttention;
