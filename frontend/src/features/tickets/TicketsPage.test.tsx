import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  GET: vi.fn(),
  POST: vi.fn(),
  PATCH: vi.fn(),
  DELETE: vi.fn(),
}));

vi.mock("../../api/client", () => ({
  api,
  errorDetail: async (_r: Response, body: unknown) =>
    (body as { detail?: string })?.detail ?? "Request failed",
}));

import TicketsPage from "./TicketsPage";
import TicketDetail from "./TicketDetail";
import { renderWithRouter } from "../../test-utils";
import type { UserPublic } from "../../api/client";

const USER: UserPublic = {
  id: 7,
  full_name: "Riya Patel",
  email: "riya@example.com",
  role: "team_member",
  team: { id: 2, name: "Operations" },
  is_active: true,
};

const TICKET = {
  id: 1,
  category: { id: 2, name: "Infra Issue", needs_approval: false },
  description: "VPN drops every hour",
  priority: "high",
  status: "open",
  created_by: { id: 7, full_name: "Riya Patel", role: "team_member" },
  assigned_to: null,
  rejection_reason: null,
  created_at: "2026-10-31T10:15:00",
};

const ACTIVE_CATEGORY = { ...TICKET.category, is_active: true };

const ADMIN: UserPublic = {
  ...USER,
  id: 1,
  full_name: "Admin",
  email: "admin@example.com",
  role: "super_admin",
  team: null,
};

beforeEach(() => {
  vi.resetAllMocks();
  api.GET.mockImplementation(async (path: string) => {
    if (path === "/api/tickets") return { data: [TICKET] };
    if (path === "/api/categories") return { data: [ACTIVE_CATEGORY] };
    return { data: [] };
  });
});

describe("TicketsPage", () => {
  it("renders the ticket list with its status and no inline form", async () => {
    renderWithRouter(<TicketsPage user={USER} />);
    expect(await screen.findByText("VPN drops every hour")).toBeInTheDocument();
    expect(screen.getAllByText("open").length).toBeGreaterThan(0);
    expect(screen.queryByPlaceholderText("What is the problem?")).not.toBeInTheDocument();
  });

  it("provides a New Ticket action navigating to /tickets/new", async () => {
    renderWithRouter(<TicketsPage user={USER} />);
    const newLink = await screen.findByRole("link", { name: /new ticket/i });
    expect(newLink).toBeInTheDocument();
    expect(newLink).toHaveAttribute("href", "/tickets/new");
  });
});

describe("TicketDetail", () => {
  it("renders fields, status badge, and the history timeline", async () => {
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/tickets/{ticket_id}")
        return {
          data: {
            ...TICKET,
            assigned_to: {
              id: 9,
              full_name: "Sam Osei",
              role: "team_member",
            },
          },
        };
      if (path === "/api/tickets/{ticket_id}/history")
        return {
          data: [
            {
              id: 1,
              event_type: "created",
              actor: { id: 7, full_name: "Riya Patel", role: "team_member" },
              from_status: null,
              to_status: "open",
              previous_assignee: null,
              new_assignee: null,
              reason: null,
              created_at: "2026-10-31T10:15:00",
            },
            {
              id: 2,
              event_type: "assigned",
              actor: { id: 1, full_name: "Admin", role: "super_admin" },
              from_status: null,
              to_status: null,
              previous_assignee: null,
              new_assignee: { id: 9, full_name: "Sam Osei", role: "team_member" },
              reason: null,
              created_at: "2026-10-31T10:20:00",
            },
          ],
        };
      return { data: [] };
    });

    renderWithRouter(<TicketDetail ticketId={1} user={ADMIN} onBack={() => {}} />);

    expect(await screen.findByText("VPN drops every hour")).toBeInTheDocument();
    // Assignee appears in the summary field and in the history entry.
    expect(screen.getAllByText("Sam Osei").length).toBeGreaterThan(0);
    expect(await screen.findByText("assigned")).toBeInTheDocument();
    expect(screen.getByText("created")).toBeInTheDocument();
  });

  it("shows the rejection reason when rejected", async () => {
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/tickets/{ticket_id}")
        return {
          data: {
            ...TICKET,
            status: "rejected",
            rejection_reason: "Duplicate of an existing request",
          },
        };
      if (path === "/api/tickets/{ticket_id}/history") return { data: [] };
      return { data: [] };
    });
    renderWithRouter(<TicketDetail ticketId={1} user={USER} onBack={() => {}} />);
    expect(
      await screen.findByText(/Duplicate of an existing request/),
    ).toBeInTheDocument();
  });
});

// --- feature 005: search/filter/sort bar ---------------------------------------

const ADMIN_USER: UserPublic = { ...ADMIN };

describe("TicketsPage — search, filters, sort (feature 005)", () => {
  it("sends combined filters and priority sort to the API", async () => {
    renderWithRouter(<TicketsPage user={ADMIN_USER} />);
    await screen.findByText("VPN drops every hour");

    await userEvent.type(screen.getByLabelText("Search tickets"), "vpn");
    await userEvent.selectOptions(
      screen.getByLabelText("Filter by status"),
      "open",
    );
    await userEvent.selectOptions(
      screen.getByLabelText("Filter by priority"),
      "high",
    );
    await userEvent.selectOptions(screen.getByLabelText("Sort by"), "priority");

    await waitFor(() => {
      const calls = api.GET.mock.calls as [string, unknown][];
      const last = calls.filter(([path]) => path === "/api/tickets").pop();
      expect(last?.[1]).toEqual({
        params: {
          query: {
            q: "vpn",
            status: "open",
            priority: "high",
            sort: "priority",
            order: "desc",
          },
        },
      });
    });
  });

  it("shows a no-match empty state with the active filters and a clear action", async () => {
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/tickets") return { data: [] };
      if (path === "/api/categories") return { data: [ACTIVE_CATEGORY] };
      if (path === "/api/users") return { data: [] };
      return { data: [] };
    });
    renderWithRouter(<TicketsPage user={ADMIN_USER} />);

    await userEvent.selectOptions(
      await screen.findByLabelText("Filter by status"),
      "done",
    );
    expect(await screen.findByText(/No tickets match/)).toBeInTheDocument();
    // Active filters are visible and can be cleared.
    expect(screen.getByText(/status: done/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Clear filters" }));
    await waitFor(() => {
      const calls = api.GET.mock.calls as [string, unknown][];
      const last = calls.filter(([path]) => path === "/api/tickets").pop();
      expect(last?.[1]).toEqual({ params: { query: {} } });
    });
    expect(screen.queryByText(/No tickets match/)).not.toBeInTheDocument();
  });

  it("row action link and badges have accessible names (US8)", async () => {
    renderWithRouter(<TicketsPage user={ADMIN_USER} />);
    await screen.findByText("VPN drops every hour");

    const viewLink = screen.getByRole("link", { name: "View ticket #1" });
    expect(viewLink).toBeInTheDocument();
    expect(viewLink).toHaveAttribute("href", "/tickets/1");

    const badges = screen.getAllByRole("status");
    expect(badges.some((b) => b.textContent?.includes("Open"))).toBe(true);
  });
});
