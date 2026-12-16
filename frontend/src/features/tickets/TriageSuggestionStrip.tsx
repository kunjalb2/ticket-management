import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import {
  type TriageCategoryRef,
  type TriageSuggestionResult,
} from "../../api/client";

export interface TriageSuggestionParts {
  category: TriageCategoryRef | null;
  priority: TriageSuggestionResult["priority"];
  summary: string | null;
  rationale: string | null;
}

interface TriageSuggestionStripProps {
  /** The latest typed outcome (null → nothing rendered). */
  result: TriageSuggestionResult | null;
  loading: boolean;
  /** Apply pre-fills the form fields only (FR-004) — never submits. */
  onApply: (parts: TriageSuggestionParts) => void;
  /** Dismiss leaves the form untouched (FR-006). */
  onDismiss: () => void;
}

/**
 * Dismissible suggestion strip (feature 015, T012). Suggestion case shows
 * category / optional priority / one-line summary / brief rationale with
 * Apply + Dismiss. The no-suggestion case is deliberately calm and
 * unobtrusive — never an error banner (FR-007).
 */
export function TriageSuggestionStrip({
  result,
  loading,
  onApply,
  onDismiss,
}: TriageSuggestionStripProps) {
  if (loading) {
    return (
      <div
        data-testid="triage-strip"
        className="mb-4 rounded border border-blue-100 bg-blue-50 p-3 text-sm text-blue-700"
        aria-live="polite"
      >
        Getting a suggestion…
      </div>
    );
  }

  if (!result) {
    return null;
  }

  if (result.status === "no_suggestion") {
    return (
      <div
        data-testid="triage-strip"
        className="mb-4 rounded border border-gray-200 bg-gray-50 p-3 text-sm text-gray-500"
        aria-live="polite"
      >
        No suggestion available right now — you can fill in the fields
        yourself and try again.
      </div>
    );
  }

  const parts: TriageSuggestionParts = {
    category: result.category ?? null,
    priority: result.priority ?? null,
    summary: result.summary ?? null,
    rationale: result.rationale ?? null,
  };

  return (
    <div
      data-testid="triage-strip"
      className="mb-4 rounded border border-indigo-200 bg-indigo-50 p-3"
      aria-live="polite"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-medium uppercase tracking-wide text-indigo-500">
            Suggested triage
          </p>
          <div className="mt-1 flex flex-wrap items-center gap-2">
            {parts.category && (
              <span
                data-testid="triage-category"
                className="text-sm font-semibold text-gray-900"
              >
                {parts.category.name}
              </span>
            )}
            {parts.priority && (
              <Badge kind="priority" value={parts.priority}>
                {parts.priority}
              </Badge>
            )}
          </div>
          {parts.summary && (
            <p data-testid="triage-summary" className="mt-1 text-sm text-gray-700">
              {parts.summary}
            </p>
          )}
          {parts.rationale && (
            <p
              data-testid="triage-rationale"
              className="mt-1 text-xs italic text-gray-500"
            >
              {parts.rationale}
            </p>
          )}
        </div>
        <div className="flex shrink-0 gap-2">
          <Button
            type="button"
            variant="primary"
            size="sm"
            data-testid="triage-apply"
            onClick={() => onApply(parts)}
          >
            Apply
          </Button>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            data-testid="triage-dismiss"
            onClick={onDismiss}
          >
            Dismiss
          </Button>
        </div>
      </div>
    </div>
  );
}

export default TriageSuggestionStrip;
