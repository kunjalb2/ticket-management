import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, errorDetail } from "../../api/client";

/** Shared query namespace for the assistant conversation. */
export const ASSISTANT_KEY = "assistant";

/**
 * The signed-in user's ongoing conversation, oldest first, plus any live
 * pending action (refresh safety, FR-008; contracts/assistant-api.md).
 */
export function useAssistantThread() {
  return useQuery({
    queryKey: [ASSISTANT_KEY, "thread"],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/assistant/messages");
      if (error) throw new Error("Failed to load conversation");
      return data;
    },
  });
}

/**
 * Send one chat message; the backend runs the full bounded turn and
 * returns both persisted messages plus any pending draft awaiting
 * confirmation (FR-007 — no streaming; the working indicator comes from
 * mutation `isPending`). No optimistic writes: the invalidation re-reads
 * the persisted thread.
 */
export function useSendAssistantMessage() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (content: string) => {
      const { data, error, response } = await api.POST("/api/assistant/messages", {
        body: { content },
      });
      if (error) throw new Error(await errorDetail(response, error));
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [ASSISTANT_KEY] });
    },
  });
}

/**
 * Start a new conversation — the server hard-deletes the thread (FR-009).
 */
export function useNewAssistantConversation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const { error, response } = await api.DELETE("/api/assistant/messages");
      if (error) throw new Error(await errorDetail(response, error));
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [ASSISTANT_KEY] });
    },
  });
}

/**
 * Active categories, shared with the categories feature's query namespace.
 * Display-only: the pending-action card uses it to show a draft's category
 * NAME (the stored payload keeps the category_id the API holds).
 */
export function useActiveCategories() {
  return useQuery({
    queryKey: ["categories", { includeInactive: false }],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/categories", {});
      if (error) throw new Error("Failed to load categories");
      return data ?? [];
    },
  });
}
