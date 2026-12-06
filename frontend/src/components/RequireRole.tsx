import { ReactNode } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { type Role, type UserPublic } from "../api/client";

interface RequireRoleProps {
  roles?: Role[];
  allowSupportLeader?: boolean;
  check?: (user: UserPublic) => boolean;
  children: ReactNode;
}

/**
 * Client-side role guard for route views.
 *
 * NOTE (FR-004): The server remains the sole authority on all permissions.
 * Client guards exist solely for user experience so unauthorized views
 * are never mounted and do not issue failing network requests.
 */
export function RequireRole({
  roles,
  allowSupportLeader = false,
  check,
  children,
}: RequireRoleProps) {
  const { user, loading } = useAuth();

  if (loading) {
    return <p className="p-8 text-gray-500">Loading…</p>;
  }

  if (!user) {
    return null;
  }

  const isSupportLeader =
    user.role === "team_leader" &&
    user.team?.name.toLowerCase() === "support";

  let allowed = true;

  if (roles && roles.length > 0) {
    allowed = roles.includes(user.role);
    if (!allowed && allowSupportLeader && isSupportLeader) {
      allowed = true;
    }
  }

  if (allowed && check) {
    allowed = check(user);
  }

  if (!allowed) {
    return (
      <div className="flex flex-col items-center justify-center py-16 text-center" role="region" aria-label="Access Denied">
        <h2 className="text-xl font-bold text-gray-800">Access Denied</h2>
        <p className="mt-2 text-sm text-gray-500">
          You do not have permission to view this page.
        </p>
        <Link
          to="/dashboard"
          className="mt-4 rounded bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          Return to Dashboard
        </Link>
      </div>
    );
  }

  return <>{children}</>;
}
