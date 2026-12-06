import { screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { createMemoryRouter, RouterProvider } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ToastProvider } from "../../components/ui/Toast";
import { type UserPublic } from "../../api/client";

const api = vi.hoisted(() => ({
  GET: vi.fn(),
  POST: vi.fn(),
}));

vi.mock("../../api/client", async () => {
  const actual = await vi.importActual("../../api/client");
  return {
    ...actual,
    api,
  };
});

const LEADER_USER: UserPublic = {
  id: 2,
  full_name: "Chirag Patel",
  email: "chirag.patel@ticket.local",
  role: "team_leader",
  team: { id: 3, name: "Platform Engineering" },
  is_active: true,
};

let mockUser: UserPublic | null = LEADER_USER;

vi.mock("../../auth/AuthContext", () => ({
  useAuth: () => ({
    user: mockUser,
    loading: false,
    login: vi.fn(),
    logout: vi.fn(),
    refresh: vi.fn(),
  }),
  roleLabel: (r: string) => r,
}));

import TicketDetailPage from "./TicketDetailPage";

function renderWithRoute(ticketIdStr: string) {
  const routes = [
    {
      path: "/tickets/:id",
      element: <TicketDetailPage />,
    },
    {
      path: "/tickets",
      element: <div>Tickets List View</div>,
    },
  ];

  const router = createMemoryRouter(routes, {
    initialEntries: [`/tickets/${ticketIdStr}`],
  });

  const queryClient = new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
      },
    },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <RouterProvider router={router} />
      </ToastProvider>
    </QueryClientProvider>
  );
}

import { render } from "@testing-library/react";

describe("TicketDetailPage Error Handling", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUser = LEADER_USER;
  });

  it("renders Access Denied / ForbiddenState on 403 Forbidden response", async () => {
    api.GET.mockResolvedValue({
      data: null,
      error: { detail: "You do not have permission to view this ticket" },
      response: new Response("", { status: 403 }),
    });

    renderWithRoute("9");

    expect(await screen.findByRole("region", { name: /access denied/i })).toBeInTheDocument();
    expect(screen.getByText(/you do not have permission to view this ticket/i)).toBeInTheDocument();
    expect(screen.queryByText(/ticket not found/i)).not.toBeInTheDocument();
  });

  it("renders Ticket Not Found / NotFoundState on 404 Not Found response", async () => {
    api.GET.mockResolvedValue({
      data: null,
      error: { detail: "Ticket not found" },
      response: new Response("", { status: 404 }),
    });

    renderWithRoute("99999");

    expect(await screen.findByRole("region", { name: /ticket not found/i })).toBeInTheDocument();
    expect(screen.getByText(/the requested ticket could not be found/i)).toBeInTheDocument();
    expect(screen.queryByText(/access denied/i)).not.toBeInTheDocument();
  });

  it("renders ticket content when API returns 200 OK", async () => {
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/tickets/{ticket_id}") {
        return {
          data: {
            id: 4,
            description: "Office floor 2 switch dropping VLAN packets",
            priority: "critical",
            status: "done",
            category: { id: 1, name: "Network" },
            created_by: { id: 5, full_name: "Parth Mehta", role: "team_member" },
            assigned_to: { id: 8, full_name: "Priya Bhavsar", role: "team_member" },
            created_at: "2026-11-01T00:00:00",
          },
          error: null,
          response: new Response("", { status: 200 }),
        };
      }
      if (path === "/api/tickets/{ticket_id}/history") {
        return { data: [], error: null };
      }
      return { data: [], error: null };
    });

    renderWithRoute("4");

    expect(
      await screen.findByText("Office floor 2 switch dropping VLAN packets")
    ).toBeInTheDocument();
  });

  it("shows the Awaiting response indicator when awaiting_response is true", async () => {
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/tickets/{ticket_id}") {
        return {
          data: {
            id: 4,
            description: "VPN error 809 on connect",
            priority: "high",
            status: "in_progress",
            awaiting_response: true,
            category: { id: 1, name: "Network" },
            created_by: { id: 5, full_name: "Parth Mehta", role: "team_member" },
            assigned_to: { id: 8, full_name: "Priya Bhavsar", role: "team_member" },
            created_at: "2026-11-01T00:00:00",
          },
          error: null,
          response: new Response("", { status: 200 }),
        };
      }
      if (path === "/api/tickets/{ticket_id}/history") {
        return { data: [], error: null };
      }
      return { data: [], error: null };
    });

    renderWithRoute("4");
    expect(await screen.findByTestId("awaiting-response")).toBeInTheDocument();
  });

  it("hides the Awaiting response indicator when awaiting_response is false", async () => {
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/tickets/{ticket_id}") {
        return {
          data: {
            id: 4,
            description: "VPN error 809 on connect",
            priority: "high",
            status: "in_progress",
            awaiting_response: false,
            category: { id: 1, name: "Network" },
            created_by: { id: 5, full_name: "Parth Mehta", role: "team_member" },
            assigned_to: { id: 8, full_name: "Priya Bhavsar", role: "team_member" },
            created_at: "2026-11-01T00:00:00",
          },
          error: null,
          response: new Response("", { status: 200 }),
        };
      }
      if (path === "/api/tickets/{ticket_id}/history") {
        return { data: [], error: null };
      }
      return { data: [], error: null };
    });

    renderWithRoute("4");
    await screen.findByText("VPN error 809 on connect");
    expect(screen.queryByTestId("awaiting-response")).not.toBeInTheDocument();
  });

  it("renders a commented history entry with actor name (SC-006)", async () => {
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/tickets/{ticket_id}") {
        return {
          data: {
            id: 4,
            description: "Network issues",
            priority: "medium",
            status: "open",
            awaiting_response: false,
            category: { id: 1, name: "Network" },
            created_by: { id: 5, full_name: "Parth Mehta", role: "team_member" },
            assigned_to: { id: 8, full_name: "Priya Bhavsar", role: "team_member" },
            created_at: "2026-11-01T00:00:00",
          },
          error: null,
          response: new Response("", { status: 200 }),
        };
      }
      if (path === "/api/tickets/{ticket_id}/history") {
        return {
          data: [
            {
              id: 9,
              event_type: "commented",
              actor: { id: 8, full_name: "Priya Bhavsar", role: "team_member" },
              from_status: null,
              to_status: null,
              previous_assignee: null,
              new_assignee: null,
              reason: null,
              detail: { comment_id: 41 },
              created_at: "2026-11-07T10:15:00",
            },
          ],
          error: null,
        };
      }
      return { data: [], error: null };
    });

    renderWithRoute("4");
    const entry = await screen.findByText("commented");
    expect(entry).toBeInTheDocument();
    const historyItem = entry.closest("li");
    expect(historyItem?.textContent).toContain("Priya Bhavsar");
  });
});

