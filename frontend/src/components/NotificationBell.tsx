import { Link } from "react-router-dom";
import { Bell } from "lucide-react";
import { useUnreadCount } from "../features/notifications/hooks";

/**
 * Shell chrome: unread badge linking to the /notifications view
 * (feature 008, research D12 — badge is not a primary view, so no route).
 */
export function NotificationBell() {
  const unread = useUnreadCount();
  const count = unread.data?.unread_count ?? 0;

  return (
    <Link
      to="/notifications"
      aria-label={
        count > 0 ? `Notifications (${count} unread)` : "Notifications"
      }
      className="relative inline-flex items-center rounded-md p-2 text-gray-600 hover:bg-gray-100 hover:text-gray-900"
      data-testid="notification-bell"
    >
      <Bell size={18} aria-hidden />
      {count > 0 && (
        <span
          className="absolute -right-1 -top-1 inline-flex h-4 min-w-4 items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-semibold leading-none text-white"
          data-testid="unread-badge"
        >
          {count > 99 ? "99+" : count}
        </span>
      )}
    </Link>
  );
}
