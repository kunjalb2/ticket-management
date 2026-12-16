import { Modal } from "../../components/ui/Modal";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import type { EscalationFlag } from "../../api/client";
import { useApplyEscalation } from "./hooks";

interface EscalationConfirmModalProps {
  /** The flag being escalated — null renders nothing (closed). */
  flag: EscalationFlag | null;
  onClose: () => void;
}

/**
 * The explicit human confirmation gate (feature 016, US2 — FR-005,
 * SC-002). Confirming sends exactly one apply mutation echoing the
 * recommendation verbatim; cancelling or closing sends nothing at all —
 * the server never sees a cancelled confirmation (US2-3).
 */
export function EscalationConfirmModal({
  flag,
  onClose,
}: EscalationConfirmModalProps) {
  const apply = useApplyEscalation();
  const conflict =
    apply.error instanceof Error && "status" in apply.error
      ? (apply.error as { status?: number; detail?: string })
      : null;

  if (!flag) return null;

  return (
    <Modal open onClose={onClose} title="Confirm priority escalation">
      <div className="space-y-4">
        <p className="text-sm text-gray-700">
          Raise ticket{" "}
          <span className="font-mono font-semibold">#{flag.ticket_id}</span>{" "}
          from{" "}
          <Badge kind="priority" value={flag.priority}>
            {flag.priority}
          </Badge>{" "}
          to{" "}
          <Badge kind="priority" value={flag.suggested_priority ?? ""}>
            {flag.suggested_priority}
          </Badge>
          ?
        </p>

        <div className="rounded-md border border-gray-200 bg-gray-50 p-3 text-sm">
          <p className="text-gray-700">{flag.reason_text}</p>
          {flag.rationale && (
            <p className="mt-1 text-xs text-gray-500">{flag.rationale}</p>
          )}
          <p className="mt-2 text-xs text-gray-400">
            Recommendation source:{" "}
            {flag.evaluation_layer === "ai_enriched"
              ? "AI-enriched evaluation"
              : "rule-based evaluation"}
          </p>
        </div>

        {conflict && (
          <p
            data-testid="escalation-conflict"
            className="rounded-md border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800"
          >
            {conflict.detail ?? "This escalation can no longer be applied."}
          </p>
        )}

        <div className="flex justify-end gap-2">
          <Button
            variant="secondary"
            onClick={onClose}
            data-testid="cancel-escalate"
          >
            Cancel
          </Button>
          <Button
            variant="primary"
            loading={apply.isPending}
            onClick={() => {
              apply.mutate(
                {
                  ticketId: flag.ticket_id,
                  body: {
                    risk_reason: flag.risk_reason,
                    suggested_priority: flag.suggested_priority!,
                    rationale: flag.rationale ?? null,
                    evaluation_layer: flag.evaluation_layer,
                    model: null,
                  },
                },
                { onSuccess: onClose },
              );
            }}
            data-testid="confirm-escalate"
          >
            Escalate to {flag.suggested_priority}
          </Button>
        </div>
      </div>
    </Modal>
  );
}
