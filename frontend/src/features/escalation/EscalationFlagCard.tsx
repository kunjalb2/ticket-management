import { Link } from "react-router-dom";
import { AlertTriangle, ArrowUpCircle, MessageCircleQuestion } from "lucide-react";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { formatDate } from "../../lib/format";
import type { EscalationFlag } from "../../api/client";

interface EscalationFlagCardProps {
  flag: EscalationFlag;
  onEscalate: (flag: EscalationFlag) => void;
  onDismiss: (flag: EscalationFlag) => void;
}

/**
 * One derived advisory flag (feature 016, US1/US2/US3): reason text, ticket
 * link, optional one-step priority suggestion, escalate (behind the
 * confirmation modal) and dismiss (behind a lightweight confirm) actions.
 */
export function EscalationFlagCard({
  flag,
  onEscalate,
  onDismiss,
}: EscalationFlagCardProps) {
  return (
    <li
      data-testid="escalation-flag"
      data-ticket-id={flag.ticket_id}
      className="flex items-start gap-3 py-3"
    >
      {flag.risk_reason === "unanswered_question" ? (
        <MessageCircleQuestion
          className="mt-0.5 h-4 w-4 shrink-0 text-amber-600"
          aria-hidden="true"
        />
      ) : (
        <AlertTriangle
          className="mt-0.5 h-4 w-4 shrink-0 text-amber-600"
          aria-hidden="true"
        />
      )}

      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <Link
            to={`/tickets/${flag.ticket_id}`}
            className="font-mono text-xs font-semibold text-blue-700 hover:underline"
          >
            #{flag.ticket_id}
          </Link>
          <Badge kind="status" value={flag.status}>
            {flag.status.replace("_", " ")}
          </Badge>
          <Badge kind="priority" value={flag.priority}>
            {flag.priority}
          </Badge>
          {flag.suggested_priority && (
            <span
              data-testid="escalation-suggested-priority"
              className="inline-flex items-center gap-1 rounded-full bg-blue-50 px-2 py-0.5 text-xs font-medium text-blue-800"
            >
              <ArrowUpCircle className="h-3 w-3" aria-hidden="true" />
              raise to {flag.suggested_priority}
            </span>
          )}
        </div>
        <p className="mt-1 text-sm text-gray-700">{flag.reason_text}</p>
        <p className="mt-0.5 text-xs text-gray-400">
          No activity since {formatDate(flag.last_activity_at)}
        </p>
      </div>

      <div className="flex shrink-0 gap-2">
        {flag.suggested_priority && (
          <Button
            size="sm"
            variant="primary"
            onClick={() => onEscalate(flag)}
            data-testid="escalate-button"
          >
            Escalate
          </Button>
        )}
        <Button
          size="sm"
          variant="secondary"
          onClick={() => onDismiss(flag)}
          data-testid="dismiss-button"
        >
          Dismiss
        </Button>
      </div>
    </li>
  );
}
