import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type EscalationApplyInput } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import { DASHBOARD_KEY } from "../dashboard/hooks";

/** Shared query namespace for escalation-flag reads (feature 016). */
export const ESCALATION_FLAGS_KEY = "escalation-flags";

/** Typed mutation error carrying the HTTP status + server detail. */
export class EscalationMutationError extends Error {
  status: number;
  detail: string;
  constructor(status: number, detail: string) {
    super(detail);
    this.name = "EscalationMutationError";
    this.status = status;
    this.detail = detail;
  }
}

function toMutationError(
  error: unknown,
  response: Response | undefined,
): EscalationMutationError {
  const status = response?.status ?? 0;
  const detail =
    typeof error === "object" && error !== null && "detail" in error
      ? String((error as { detail: unknown }).detail)
      : `Request failed (${status})`;
  return new EscalationMutationError(status, detail);
}

/** Ticket-detail queries use this namespace (feature 003). */
const TICKETS_KEY = "tickets";

/** Leader/admin audience only (FR-008) — members never fetch flags (SC-005). */
export function isEscalationAudience(
  role: string | undefined,
): boolean {
  return role === "team_leader" || role === "super_admin";
}

/**
 * The scoped flag evaluation for the caller (US1) — a SEPARATE query so a
 * slow AI enrichment can never delay the dashboard payload (SC-001,
 * research D13). Disabled (never called) for non-leader roles.
 */
export function useEscalationFlags() {
  const { user } = useAuth();
  return useQuery({
    queryKey: [ESCALATION_FLAGS_KEY],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/escalation-flags");
      if (error) throw new Error("Failed to load escalation flags");
      return data;
    },
    enabled: isEscalationAudience(user?.role),
  });
}

/** Apply a confirmed priority escalation (US2) — echoes the recommendation. */
export function useApplyEscalation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({
      ticketId,
      body,
    }: {
      ticketId: number;
      body: EscalationApplyInput;
    }) => {
      const { data, error, response } = await api.POST(
        "/api/escalation-flags/{ticket_id}/escalate",
        { params: { path: { ticket_id: ticketId } }, body },
      );
      if (error) throw toMutationError(error, response);
      return data;
    },
    onSuccess: () => {
      // Flags list + dashboard summary + any cached ticket views refetch.
      void queryClient.invalidateQueries({ queryKey: [ESCALATION_FLAGS_KEY] });
      void queryClient.invalidateQueries({ queryKey: [DASHBOARD_KEY] });
      void queryClient.invalidateQueries({ queryKey: [TICKETS_KEY] });
    },
  });
}

/** Dismiss a flag against its current occurrence (US3). */
export function useDismissFlag() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({
      ticketId,
      riskReason,
    }: {
      ticketId: number;
      riskReason: "staleness" | "unanswered_question";
    }) => {
      const { data, error, response } = await api.POST(
        "/api/escalation-flags/{ticket_id}/dismiss",
        {
          params: { path: { ticket_id: ticketId } },
          body: { risk_reason: riskReason },
        },
      );
      if (error) throw toMutationError(error, response);
      return data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: [ESCALATION_FLAGS_KEY] });
    },
  });
}
