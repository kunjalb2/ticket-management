import { Navigate, type RouteObject } from "react-router-dom";
import App from "./App";
import { RequireRole } from "./components/RequireRole";
import { NotFoundState } from "./components/NotFoundState";

import DashboardPage from "./features/dashboard/DashboardPage";
import TicketsPage from "./features/tickets/TicketsPage";
import TicketBoardPage from "./features/tickets/board/TicketBoardPage";
import NewTicketPage from "./features/tickets/NewTicketPage";
import TicketDetailPage from "./features/tickets/TicketDetailPage";
import ApprovalsQueue from "./features/tickets/ApprovalsQueue";
import TeamsPage from "./features/teams/TeamsPage";
import TeamDetailPage from "./features/teams/TeamDetailPage";
import UsersPage from "./features/users/UsersPage";
import UserDetailPage from "./features/users/UserDetailPage";
import CategoriesPage from "./features/categories/CategoriesPage";
import CategoryDetailPage from "./features/categories/CategoryDetailPage";
import RosterPage from "./features/roster/TeamRosterPage";
import SkillProfilePage from "./features/skill-profile/SkillProfilePage";
import NotificationsPage from "./features/notifications/NotificationsPage";
import AssistantPage from "./features/assistant/AssistantPage";
import TriageInsightsPage from "./features/triage/TriageInsightsPage";

export const routes: RouteObject[] = [
  {
    path: "/",
    element: <App />,
    children: [
      {
        index: true,
        element: <Navigate to="/dashboard" replace />,
      },
      {
        path: "dashboard",
        element: <DashboardPage />,
      },
      {
        path: "tickets",
        element: <TicketsPage />,
      },
      {
        path: "tickets/new",
        element: <NewTicketPage />,
      },
      {
        path: "tickets/board",
        // Feature 009 (FR-006): the board is a team_member experience —
        // leaders and admins have the approvals queue instead.
        element: (
          <RequireRole roles={["team_member"]}>
            <TicketBoardPage />
          </RequireRole>
        ),
      },
      {
        path: "tickets/:id",
        element: <TicketDetailPage />,
      },
      {
        path: "approvals",
        element: (
          <RequireRole roles={["super_admin", "team_leader"]}>
            <ApprovalsQueue />
          </RequireRole>
        ),
      },
      {
        path: "teams",
        element: (
          <RequireRole roles={["super_admin"]}>
            <TeamsPage />
          </RequireRole>
        ),
      },
      {
        path: "teams/new",
        element: (
          <RequireRole roles={["super_admin"]}>
            <TeamsPage />
          </RequireRole>
        ),
      },
      {
        path: "teams/:id",
        element: (
          <RequireRole roles={["super_admin"]}>
            <TeamDetailPage />
          </RequireRole>
        ),
      },
      {
        path: "users",
        element: (
          <RequireRole roles={["super_admin"]}>
            <UsersPage />
          </RequireRole>
        ),
      },
      {
        path: "users/:id",
        element: (
          <RequireRole roles={["super_admin"]}>
            <UserDetailPage />
          </RequireRole>
        ),
      },
      {
        path: "categories",
        element: <CategoriesPage />,
      },
      {
        path: "categories/new",
        element: (
          <RequireRole roles={["super_admin"]}>
            <CategoriesPage />
          </RequireRole>
        ),
      },
      {
        path: "categories/:id",
        element: <CategoryDetailPage />,
      },
      {
        path: "roster",
        element: (
          <RequireRole roles={["team_leader", "super_admin"]}>
            <RosterPage />
          </RequireRole>
        ),
      },
      {
        path: "profile",
        element: (
          <RequireRole roles={["team_member", "team_leader", "super_admin"]}>
            <SkillProfilePage />
          </RequireRole>
        ),
      },
      {
        path: "notifications",
        element: (
          <RequireRole roles={["team_member", "team_leader", "super_admin"]}>
            <NotificationsPage />
          </RequireRole>
        ),
      },
      {
        // Feature 013: the assistant is available to every signed-in role
        // (spec FR-006) — plain auth guard, no role restriction.
        path: "assistant",
        element: <AssistantPage />,
      },
      {
        // Feature 015: leader-scoped triage suggestion accuracy (FR-010) —
        // URL-routed primary view (Principle VIII), members get 403
        // server-side and no nav entry client-side.
        path: "triage-insights",
        element: (
          <RequireRole roles={["team_leader", "super_admin"]}>
            <TriageInsightsPage />
          </RequireRole>
        ),
      },
      {
        path: "*",
        element: (
          <NotFoundState
            title="Page Not Found"
            message="The page you requested does not exist."
            backTo="/dashboard"
            backLabel="Return to Dashboard"
          />
        ),
      },
    ],
  },
];
