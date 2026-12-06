import { Link } from "react-router-dom";
import { BellRing, HelpCircle, MessageSquare, RefreshCw } from "lucide-react";
import {
  useMarkAllRead,
  useMarkRead,
  useNotifications,
} from "./hooks";
import { useToast } from "../../components/ui/Toast";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { Skeleton } from "../../components/ui/Skeleton";
import { formatDate } from "../../lib/format";
import type { Notification } from "../../api/client";

function NotificationRow({
  notification,
  onMarkRead,
  pending,
}: {
  notification: Notification;
  onMarkRead: (id: number) => void;
  pending: boolean;
}) {
  return (
    <li
      className={`flex items-start justify-between gap-3 border-b border-gray-100 py-3 last:border-b-0 ${
        notification.is_read ? "" : "bg-blue-50/60 -mx-2 rounded-md px-2"
      }`}
      data-testid="notification-row"
      data-unread={notification.is_read ? "false" : "true"}
    >
      <div className="min-w-0">
        <p className="flex items-center gap-2 text-sm">
          {notification.type === "question" ? (
            <HelpCircle size={14} className="shrink-0 text-amber-600" aria-hidden />
          ) : notification.type === "status_changed" ? (
            <RefreshCw size={14} className="shrink-0 text-blue-600" aria-hidden />
          ) : (
            <MessageSquare size={14} className="shrink-0 text-gray-400" aria-hidden />
          )}
          <span className={notification.is_read ? "text-gray-700" : "font-semibold text-gray-900"}>
            {notification.message}
          </span>
          {!notification.is_read && (
            <span
              className="rounded-full bg-blue-100 px-2 py-0.5 text-xs font-medium text-blue-700"
              data-testid="unread-pill"
            >
              Unread
            </span>
          )}
        </p>
        <p className="mt-1 text-xs text-gray-400">
          {formatDate(notification.created_at)} ·{" "}
          <Link
            to={`/tickets/${notification.ticket_id}`}
            className="text-blue-600 underline hover:text-blue-800"
          >
            View ticket #{notification.ticket_id}
          </Link>
        </p>
      </div>
      {!notification.is_read && (
        <Button
          size="sm"
          variant="secondary"
          loading={pending}
          onClick={() => onMarkRead(notification.id)}
        >
          Mark as read
        </Button>
      )}
    </li>
  );
}

export default function NotificationsPage() {
  const notifications = useNotifications();
  const markRead = useMarkRead();
  const markAll = useMarkAllRead();
  const { show } = useToast();

  const markAllRead = () => {
    markAll.mutate(undefined, {
      onError: (error: Error) => {
        show({
          kind: "error",
          message: error.message || "Failed to mark all notifications as read",
        });
      },
    });
  };

  // Disabled whenever there is nothing to mark (feature 012, FR-003/004):
  // no notifications at all, or unread count 0. Composes with the in-flight
  // guard so the button cannot double-fire (FR-008).
  const nothingToMark =
    (notifications.data?.items.length ?? 0) === 0 ||
    (notifications.data?.unread_count ?? 0) === 0;

  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-4 flex items-center justify-between gap-3">
        <h1 className="text-xl font-semibold text-gray-900">Notifications</h1>
        <Button
          size="sm"
          variant="secondary"
          disabled={nothingToMark || markAll.isPending}
          loading={markAll.isPending}
          onClick={markAllRead}
        >
          Mark all read
        </Button>
      </div>

      {notifications.isLoading ? (
        <div className="space-y-2" data-testid="notifications-loading">
          <Skeleton className="h-14 w-full" />
          <Skeleton className="h-14 w-full" />
          <Skeleton className="h-14 w-2/3" />
        </div>
      ) : notifications.isError ? (
        <p className="text-sm text-red-600">
          {(notifications.error as Error)?.message ?? "Failed to load notifications"}
        </p>
      ) : (notifications.data?.items.length ?? 0) === 0 ? (
        <EmptyState
          icon={BellRing}
          title="No notifications"
          message="You are all caught up — activity on your tickets will appear here."
        />
      ) : (
        <ul className="rounded-lg bg-white p-4 shadow" data-testid="notification-list">
          {(notifications.data?.items ?? []).map((n) => (
            <NotificationRow
              key={n.id}
              notification={n}
              onMarkRead={(id) => markRead.mutate(id)}
              pending={markRead.isPending && markRead.variables === n.id}
            />
          ))}
        </ul>
      )}
    </div>
  );
}
