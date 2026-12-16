import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  api,
  ApiError,
  errorDetail,
  type TicketPriority,
  type TicketStatus,
  type TriageSuggestionContext,
} from "../../api/client";

/** Shared query namespace — every ticket mutation invalidates it all. */
export const TICKETS_KEY = "tickets";

/**
 * Full search/filter/sort parameter shape (feature 005, contracts/api.md).
 * All fields optional; the server scopes first, then ANDs the filters.
 */
export type TicketListParams = {
  q?: string;
  status?: TicketStatus;
  priority?: TicketPriority;
  category_id?: number;
  assigned_to?: number;
  created_by?: number;
  team_id?: number;
  created_from?: string; // ISO date (yyyy-mm-dd)
  created_to?: string;
  sort?: "priority" | "created_at" | "updated_at";
  order?: "asc" | "desc";
};

export function useTickets(params: TicketListParams) {
  return useQuery({
    queryKey: [TICKETS_KEY, "list", params],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/tickets", {
        params: { query: params },
      });
      if (error) throw new Error("Failed to load tickets");
      return data ?? [];
    },
  });
}

export function useTicket(ticketId: number | null) {
  return useQuery({
    queryKey: [TICKETS_KEY, "detail", ticketId],
    queryFn: async () => {
      const { data, error, response } = await api.GET("/api/tickets/{ticket_id}", {
        params: { path: { ticket_id: ticketId! } },
      });
      if (error) {
        const detail = await errorDetail(response, error);
        throw new ApiError(response.status, detail);
      }
      return data;
    },
    enabled: ticketId !== null,
  });
}

export function useTicketHistory(ticketId: number | null) {
  return useQuery({
    queryKey: [TICKETS_KEY, "history", ticketId],
    queryFn: async () => {
      const { data, error } = await api.GET(
        "/api/tickets/{ticket_id}/history",
        { params: { path: { ticket_id: ticketId! } } },
      );
      if (error) throw new Error("Failed to load history");
      return data ?? [];
    },
    enabled: ticketId !== null,
  });
}

function useInvalidateTickets() {
  const queryClient = useQueryClient();
  return () => queryClient.invalidateQueries({ queryKey: [TICKETS_KEY] });
}

export function useCreateTicket() {
  const invalidate = useInvalidateTickets();
  return useMutation({
    mutationFn: async (body: {
      category_id: number;
      description: string;
      priority: TicketPriority;
      /** Feature 015: echo of the shown suggestion, present ONLY when a
       * suggestion strip was displayed for this form session (research D5). */
      triage_suggestion?: TriageSuggestionContext | null;
    }) => {
      const { data, error, response } = await api.POST("/api/tickets", { body });
      if (error) throw new Error(await errorDetail(response, error));
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useDecideTicket() {
  const invalidate = useInvalidateTickets();
  return useMutation({
    mutationFn: async (input: {
      ticketId: number;
      action: "approve" | "reject";
      reason?: string;
    }) => {
      const { error, response } =
        input.action === "reject"
          ? await api.POST("/api/tickets/{ticket_id}/reject", {
              params: { path: { ticket_id: input.ticketId } },
              body: { reason: input.reason ?? null },
            })
          : await api.POST("/api/tickets/{ticket_id}/approve", {
              params: { path: { ticket_id: input.ticketId } },
            });
      if (error) throw new Error(await errorDetail(response, error));
    },
    onSuccess: invalidate,
  });
}

export function useAssignTicket() {
  const invalidate = useInvalidateTickets();
  return useMutation({
    mutationFn: async (input: { ticketId: number; assigneeId: number }) => {
      const { error, response } = await api.POST("/api/tickets/{ticket_id}/assign", {
        params: { path: { ticket_id: input.ticketId } },
        body: { assignee_id: input.assigneeId },
      });
      if (error) throw new Error(await errorDetail(response, error));
    },
    onSuccess: invalidate,
  });
}

export function useChangeStatus() {
  const invalidate = useInvalidateTickets();
  return useMutation({
    mutationFn: async (input: {
      ticketId: number;
      toStatus: TicketStatus;
      /** Feature 009: "board" when a Kanban drag initiated the change —
       * the backend notes the method in the history detail. */
      source?: "board";
    }) => {
      const { error, response } = await api.POST("/api/tickets/{ticket_id}/status", {
        params: { path: { ticket_id: input.ticketId } },
        body: { to_status: input.toStatus, source: input.source ?? null },
      });
      if (error) throw new Error(await errorDetail(response, error));
    },
    onSuccess: invalidate,
  });
}

// --- Comments (feature 008) ---------------------------------------------------

/** Chronological comment thread for one ticket (contracts/api.md). */
export function useTicketComments(ticketId: number | null) {
  return useQuery({
    queryKey: [TICKETS_KEY, "comments", ticketId],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/tickets/{ticket_id}/comments", {
        params: { path: { ticket_id: ticketId! } },
      });
      if (error) throw new Error("Failed to load comments");
      return data ?? [];
    },
    enabled: ticketId !== null,
  });
}

export function useAddComment(ticketId: number) {
  const invalidate = useInvalidateTickets();
  return useMutation({
    mutationFn: async (body: { body: string; is_question: boolean }) => {
      const { data, error, response } = await api.POST(
        "/api/tickets/{ticket_id}/comments",
        { params: { path: { ticket_id: ticketId } }, body },
      );
      if (error) throw new Error(await errorDetail(response, error));
      return data;
    },
    onSuccess: invalidate,
  });
}
