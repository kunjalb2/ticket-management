import { useState } from "react";
import { ShieldAlert } from "lucide-react";
import { Card } from "../../components/ui/Card";
import { Modal } from "../../components/ui/Modal";
import { Button } from "../../components/ui/Button";
import { formatCount } from "../../lib/format";
import type { EscalationFlag } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import {
  isEscalationAudience,
  useDismissFlag,
  useEscalationFlags,
} from "./hooks";
import { EscalationFlagCard } from "./EscalationFlagCard";
import { EscalationConfirmModal } from "./EscalationConfirmModal";

const DEGRADED_NOTES: Record<string, string> = {
  misconfigured: "AI enrichment is not configured — showing rule-based reasons.",
  unavailable: "AI enrichment is temporarily unavailable — showing rule-based reasons.",
  timeout: "AI enrichment timed out — showing rule-based reasons.",
  invalid_response: "AI enrichment was unusable — showing rule-based reasons.",
};

/**
 * Escalation-risk section for leader/admin dashboards (feature 016, US1 +
 * US4, research D13). Own query — never delays the dashboard payload
 * (SC-001); absent entirely for Team Members (SC-005). Degradation is a
 * calm in-section note, never an error banner (FR-011).
 */
export function EscalationRiskSection() {
  const { user } = useAuth();
  const enabled = isEscalationAudience(user?.role);
  const flagsQuery = useEscalationFlags();
  const dismiss = useDismissFlag();

  const [escalating, setEscalating] = useState<EscalationFlag | null>(null);
  const [dismissing, setDismissing] = useState<EscalationFlag | null>(null);

  // SC-005: the section simply does not exist for non-leader roles.
  if (!enabled) return null;

  const payload = flagsQuery.data;
  const degraded =
    payload != null &&
    payload.evaluation.layer === "rule_based" &&
    payload.evaluation.reason != null;

  return (
    <Card elev="raised" title={undefined}>
      <section data-testid="escalation-section" aria-label="Escalation risk">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <ShieldAlert className="h-5 w-5 text-amber-600" aria-hidden="true" />
          <h3 className="font-semibold text-gray-900">Escalation risk</h3>
        </div>
        {payload && (
          <div
            data-testid="escalation-summary"
            className="flex items-center gap-4 text-xs text-gray-500"
            aria-label="Escalation activity summary"
          >
            <span data-testid="escalation-summary-active">
              <span className="font-semibold text-gray-800">
                {formatCount(payload.summary.active)}
              </span>{" "}
              at-risk
            </span>
            <span data-testid="escalation-summary-applied">
              <span className="font-semibold text-gray-800">
                {formatCount(payload.summary.applied)}
              </span>{" "}
              escalated
            </span>
            <span data-testid="escalation-summary-dismissed">
              <span className="font-semibold text-gray-800">
                {formatCount(payload.summary.dismissed)}
              </span>{" "}
              dismissed
            </span>
          </div>
        )}
      </div>

      {flagsQuery.isLoading && (
        <p className="mt-3 text-sm text-gray-500" aria-live="polite">
          Checking for at-risk tickets…
        </p>
      )}

      {flagsQuery.isError && (
        <p className="mt-3 text-sm text-gray-500">
          At-risk tickets are unavailable right now.
        </p>
      )}

      {degraded && payload && (
        <p
          data-testid="escalation-degraded"
          className="mt-3 rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-600"
        >
          {DEGRADED_NOTES[payload.evaluation.reason as string] ??
            "Showing rule-based reasons."}
        </p>
      )}

      {payload && payload.flags.length === 0 && (
        <p data-testid="escalation-empty" className="mt-3 text-sm text-gray-500">
          No at-risk tickets right now.
        </p>
      )}

      {payload && payload.flags.length > 0 && (
        <ul className="mt-1 divide-y divide-gray-100">
          {payload.flags.map((flag) => (
            <EscalationFlagCard
              key={`${flag.ticket_id}-${flag.risk_reason}`}
              flag={flag}
              onEscalate={setEscalating}
              onDismiss={setDismissing}
            />
          ))}
        </ul>
      )}

      <EscalationConfirmModal
        flag={escalating}
        onClose={() => setEscalating(null)}
      />

      {dismissing && (
        <Modal
          open
          title="Dismiss this flag?"
          onClose={() => setDismissing(null)}
        >
          <div data-testid="dismiss-confirm-modal" className="space-y-4">
            <p className="text-sm text-gray-700">
              Dismiss the escalation-risk flag on ticket{" "}
              <span className="font-mono font-semibold">
                #{dismissing.ticket_id}
              </span>
              ? It stays hidden while the same condition persists and
              re-appears fresh if the situation changes again.
            </p>
            <div className="flex justify-end gap-2">
              <Button
                variant="secondary"
                onClick={() => setDismissing(null)}
                data-testid="dismiss-cancel"
              >
                Cancel
              </Button>
              <Button
                variant="primary"
                loading={dismiss.isPending}
                onClick={() => {
                  dismiss.mutate(
                    {
                      ticketId: dismissing.ticket_id,
                      riskReason: dismissing.risk_reason,
                    },
                    { onSuccess: () => setDismissing(null) },
                  );
                }}
                data-testid="dismiss-confirm"
              >
                Dismiss flag
              </Button>
            </div>
          </div>
        </Modal>
      )}
      </section>
    </Card>
  );
}
