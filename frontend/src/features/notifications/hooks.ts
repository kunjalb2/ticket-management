import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, errorDetail } from "../../api/client";

/** Shared query namespace for notification state. */
export const NOTIFICATIONS_KEY = "notifications";

/**
 * The authenticated user's notifications, most recent first, with unread
 * count (contracts/api.md).
 */
export function useNotifications() {
  return useQuery({
    queryKey: [NOTIFICATIONS_KEY, "list"],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/notifications");
      if (error) throw new Error("Failed to load notifications");
      return data;
    },
  });
}

/**
 * Lightweight unread count for the shell badge — polled every 30s
 * (research D8) and refetched on window focus (TanStack default).
 */
export function useUnreadCount() {
  return useQuery({
    queryKey: [NOTIFICATIONS_KEY, "unread-count"],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/notifications/unread-count");
      if (error) throw new Error("Failed to load unread count");
      return data;
    },
    refetchInterval: 30_000,
  });
}

export function useMarkRead() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (notificationId: number) => {
      const { data, error, response } = await api.POST(
        "/api/notifications/{notification_id}/read",
        { params: { path: { notification_id: notificationId } } },
      );
      if (error) throw new Error(await errorDetail(response, error));
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [NOTIFICATIONS_KEY] });
    },
  });
}
