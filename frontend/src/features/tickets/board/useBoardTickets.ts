import { useCallback } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  api,
  errorDetail,
  type Ticket,
  type TicketStatus,
} from "../../../api/client";
import { TICKETS_KEY } from "../hooks";
import { useAuth } from "../../../auth/AuthContext";
import { useToast } from "../../../components/ui/Toast";
import {
  MEMBER_BOARD_STATUSES,
  SUPPORT_BOARD_STATUSES,
} from "./boardRules";

/** Which board the current user gets (research D2): members of the Support
 * team (case-insensitive) manage their assigned tickets; everyone else
 * read-only-tracks the tickets they raised. */
export type BoardVariant = "support" | "member";

export function boardVariantFor(teamName: string | undefined): BoardVariant {
  return teamName?.trim().toLowerCase() === "support" ? "support" : "member";
}

export function boardStatuses(variant: BoardVariant): readonly string[] {
  return variant === "support" ? SUPPORT_BOARD_STATUSES : MEMBER_BOARD_STATUSES;
}

/** Client-side grouping by status (research D2): the server query is
 * already scoped (assigned_to / created_by), non-actionable statuses are
 * simply dropped from the support grouping. */
export function groupByStatus(
  tickets: Ticket[],
  variant: BoardVariant
): Record<string, Ticket[]> {
  const groups: Record<string, Ticket[]> = {};
  for (const status of boardStatuses(variant)) {
    groups[status] = [];
  }
  for (const ticket of tickets) {
    const bucket = groups[ticket.status];
    if (bucket) bucket.push(ticket);
  }
  return groups;
}

/**
 * Board data + optimistic move (research D7): one TanStack Query keyed by
 * `[TICKETS_KEY, "board", variant, user.id]` over the existing list
 * endpoint; `moveTicket` patches the card into the target column via
 * `onMutate`, rolls back on error (reverting to the snapshot) and
 * invalidates the tickets namespace on success. Same-column drops
 * short-circuit before any request (FR-013).
 */
export function useBoardTickets(variant: BoardVariant) {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const toast = useToast();
  const queryKey = [TICKETS_KEY, "board", variant, user?.id];

  const query = useQuery({
    queryKey,
    queryFn: async () => {
      const filter =
        variant === "support"
          ? { assigned_to: user?.id }
          : { created_by: user?.id };
      const { data, error } = await api.GET("/api/tickets", {
        params: { query: filter },
      });
      if (error) throw new Error("Failed to load board tickets");
      // Defense in depth (the server already scopes): render only the
      // current user's own tickets on either board variant.
      return ((data ?? []) as Ticket[]).filter((t) =>
        variant === "support"
          ? t.assigned_to?.id === user?.id
          : t.created_by?.id === user?.id
      );
    },
    enabled: user !== null,
  });

  const move = useMutation({
    mutationFn: async (input: { ticketId: number; toStatus: TicketStatus }) => {
      const { error, response } = await api.POST(
        "/api/tickets/{ticket_id}/status",
        {
          params: { path: { ticket_id: input.ticketId } },
          body: { to_status: input.toStatus, source: "board" },
        }
      );
      if (error) throw new Error(await errorDetail(response, error));
    },
    onMutate: async (input) => {
      await queryClient.cancelQueries({ queryKey: [TICKETS_KEY] });
      const previous = queryClient.getQueryData<Ticket[]>(queryKey);
      queryClient.setQueryData<Ticket[]>(queryKey, (old) =>
        (old ?? []).map((t) =>
          t.id === input.ticketId ? { ...t, status: input.toStatus } : t
        )
      );
      return { previous };
    },
    onError: (error: Error, _input, context) => {
      if (context?.previous) {
        queryClient.setQueryData(queryKey, context.previous);
      }
      toast.show({ kind: "error", message: error.message });
    },
    onSuccess: () => {
      toast.show({ kind: "success", message: "Ticket status updated" });
      void queryClient.invalidateQueries({ queryKey: [TICKETS_KEY] });
    },
  });

  const moveTicket = useCallback(
    (
      ticketId: number,
      fromStatus: TicketStatus | string,
      toStatus: TicketStatus | string
    ) => {
      if (fromStatus === toStatus) return; // FR-013: same-column drop
      move.mutate({ ticketId, toStatus: toStatus as TicketStatus });
    },
    [move]
  );

  return {
    query,
    tickets: query.data ?? [],
    moveTicket,
    moving: move.isPending,
  };
}
