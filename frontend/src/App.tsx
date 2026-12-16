import { NavLink, Outlet } from "react-router-dom";
import { NotificationBell } from "./components/NotificationBell";
import { roleLabel, useAuth } from "./auth/AuthContext";
import LoginPage from "./auth/LoginPage";
import { ToastProvider } from "./components/ui/Toast";

interface NavItem {
  path: string;
  label: string;
}

export default function App() {
  const { user, loading, logout } = useAuth();

  if (loading) {
    return <p className="p-8 text-gray-500">Loading…</p>;
  }
  if (!user) {
    return <LoginPage />;
  }

  const isAdmin = user.role === "super_admin";
  const isLeader = user.role === "team_leader";
  const isSupportLeader =
    isLeader && user.team?.name.toLowerCase() === "support";

  const navItems: NavItem[] = [
    { path: "/dashboard", label: "Dashboard" },
    { path: "/tickets", label: "Tickets" },
    { path: "/assistant", label: "Assistant" },
    ...(isAdmin || isLeader
      ? [{ path: "/approvals", label: "Approvals" }]
      : []),
    ...(isAdmin
      ? [
          { path: "/teams", label: "Teams" },
          { path: "/users", label: "Users" },
        ]
      : []),
    ...(isLeader || isSupportLeader
      ? [{ path: "/roster", label: "Team Roster" }]
      : []),
    ...(isAdmin || isLeader
      ? [{ path: "/triage-insights", label: "Triage Insights" }]
      : []),
    ...(user.role === "team_member"
      ? [
          { path: "/tickets/board", label: "Board" },
          { path: "/profile", label: "My Skill Profile" },
        ]
      : []),
    { path: "/categories", label: "Categories" },
  ];

  return (
    <ToastProvider>
      <div className="min-h-screen bg-gray-100">
        <header className="flex items-center justify-between bg-white px-6 py-3 shadow">
          <span className="font-semibold">Ticket Management</span>
          <div className="flex items-center gap-4 text-sm">
            <NotificationBell />
            <span className="text-gray-500">
              {user.full_name} · {roleLabel(user.role)}
              {user.team ? ` · ${user.team.name}` : ""}
            </span>
            <button
              onClick={() => void logout()}
              className="rounded border px-3 py-1 hover:bg-gray-50"
            >
              Sign out
            </button>
          </div>
        </header>
        <nav
          className="flex gap-1 bg-white px-6 pt-2 text-sm"
          aria-label="Main Navigation"
        >
          {navItems.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              className={({ isActive }) =>
                `rounded-t px-4 py-2 ${
                  isActive
                    ? "border border-b-0 border-gray-200 bg-gray-100 font-medium text-gray-900"
                    : "text-gray-500 hover:text-gray-800"
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
        <main className="p-6">
          <Outlet />
        </main>
      </div>
    </ToastProvider>
  );
}
