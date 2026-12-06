import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  GET: vi.fn(),
  POST: vi.fn(),
  PATCH: vi.fn(),
  PUT: vi.fn(),
  DELETE: vi.fn(),
}));

vi.mock("../api/client", () => ({
  api,
  errorDetail: async (_r: Response, body: unknown) =>
    (body as { detail?: string })?.detail ?? "Request failed",
}));

import { renderWithRouter } from "../test-utils";
import NewTicketPage from "./tickets/NewTicketPage";
import ApprovalsQueue from "./tickets/ApprovalsQueue";
import TicketDetail from "./tickets/TicketDetail";
import { TeamFormModal } from "./teams/TeamFormModal";
import { UserFormModal } from "./users/UserFormModal";
import { CategoryFormModal } from "./categories/CategoryFormModal";
import { type Ticket, type UserPublic } from "../api/client";

const TEST_ADMIN: UserPublic = {
  id: 1,
  full_name: "Admin User",
  email: "admin@example.com",
  role: "super_admin",
  team: null,
  is_active: true,
};

const TEST_TICKET: Ticket = {
  id: 10,
  category: { id: 1, name: "Infra", needs_approval: false },
  description: "Server is unreachable",
  status: "open",
  priority: "high",
  created_by: { id: 3, full_name: "Developer Dave", role: "team_member" },
  assigned_to: null,
  created_at: "2026-11-01T10:00:00",
  updated_at: "2026-11-01T10:00:00",
  rejection_reason: null,
  awaiting_response: false,
};

describe("User Story 7 — Toast Notifications Across Actions (Scenario G)", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    api.PUT.mockResolvedValue({ data: {} });
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/categories") {
        return {
          data: [
            { id: 1, name: "Infra", needs_approval: false, is_active: true },
          ],
        };
      }
      if (path === "/api/teams") {
        return {
          data: [{ id: 10, name: "Support", description: null, is_active: true }],
        };
      }
      if (path.includes("/members")) {
        return {
          data: [
            {
              id: 4,
              full_name: "Support Sam",
              email: "sam@example.com",
              role: "team_member",
              team: { id: 10, name: "Support" },
              is_active: true,
            },
          ],
        };
      }
      if (path === "/api/tickets") {
        return { data: [{ ...TEST_TICKET, id: 12, status: "pending_approval" }] };
      }
      if (path.startsWith("/api/tickets/") && path.endsWith("/history")) {
        return { data: [] };
      }
      if (path.startsWith("/api/tickets/")) {
        return { data: TEST_TICKET };
      }
      return { data: [] };
    });
  });

  it("shows success toast when a ticket is created", async () => {
    const userEvt = userEvent.setup();
    api.POST.mockResolvedValue({
      data: {
        id: 77,
        description: "New mouse needed",
        priority: "low",
        category_id: 1,
      },
    });

    renderWithRouter(<NewTicketPage />, { route: "/tickets/new", user: TEST_ADMIN });
    await screen.findByText("Infra");

    await userEvt.selectOptions(screen.getByLabelText("Category"), "1");
    await userEvt.selectOptions(screen.getByLabelText("Priority"), "low");
    await userEvt.type(screen.getByLabelText("Description"), "New mouse needed");
    await userEvt.click(screen.getByRole("button", { name: /create ticket/i }));

    const toastViewport = screen.getByTestId("toast-viewport");
    const toast = await within(toastViewport).findByText("Ticket #77 created successfully");
    expect(toast).toBeInTheDocument();
    expect(toast.closest("[role='status']")).toHaveAttribute("aria-live", "polite");
  });

  it("shows success toast when a ticket is approved", async () => {
    const userEvt = userEvent.setup();
    api.POST.mockResolvedValue({ data: { ...TEST_TICKET, id: 12, status: "open" } });

    renderWithRouter(<ApprovalsQueue />, { user: TEST_ADMIN });
    const approveBtn = await screen.findByRole("button", { name: "Approve" });
    await userEvt.click(approveBtn);

    const confirmBtn = screen.getByRole("button", { name: /confirm/i });
    await userEvt.click(confirmBtn);

    const toastViewport = screen.getByTestId("toast-viewport");
    const toast = await within(toastViewport).findByText("Ticket #12 approved");
    expect(toast).toBeInTheDocument();
  });

  it("shows success toast when a ticket is rejected", async () => {
    const userEvt = userEvent.setup();
    api.POST.mockResolvedValue({ data: { ...TEST_TICKET, id: 12, status: "rejected" } });

    renderWithRouter(<ApprovalsQueue />, { user: TEST_ADMIN });
    const rejectBtn = await screen.findByRole("button", { name: /reject/i });
    await userEvt.click(rejectBtn);

    const confirmBtn = screen.getByRole("button", { name: "Confirm" });
    await userEvt.click(confirmBtn);

    const toastViewport = screen.getByTestId("toast-viewport");
    const toast = await within(toastViewport).findByText("Ticket #12 rejected");
    expect(toast).toBeInTheDocument();
  });

  it("shows success toast when a ticket is assigned", async () => {
    const userEvt = userEvent.setup();
    api.POST.mockResolvedValue({ data: { ...TEST_TICKET, assigned_to: { id: 4, full_name: "Support Sam" } } });

    renderWithRouter(
      <TicketDetail ticketId={10} user={TEST_ADMIN} onBack={() => {}} />,
      { user: TEST_ADMIN }
    );

    await screen.findByRole("heading", { name: /#10 · Infra/ });
    const select = await screen.findByRole("combobox", { name: "Assignee" });
    await userEvt.selectOptions(select, "4");
    await userEvt.click(screen.getByRole("button", { name: "Assign" }));

    const toastViewport = screen.getByTestId("toast-viewport");
    const toast = await within(toastViewport).findByText("Ticket #10 assigned");
    expect(toast).toBeInTheDocument();
  });

  it("shows success toast when a ticket status is changed", async () => {
    const userEvt = userEvent.setup();
    api.POST.mockResolvedValue({ data: { ...TEST_TICKET, status: "in_progress" } });

    renderWithRouter(
      <TicketDetail ticketId={10} user={TEST_ADMIN} onBack={() => {}} />,
      { user: TEST_ADMIN }
    );

    await screen.findByRole("heading", { name: /#10 · Infra/ });
    const statusBtn = await screen.findByRole("button", { name: "→ in progress" });
    await userEvt.click(statusBtn);

    const toastViewport = screen.getByTestId("toast-viewport");
    const toast = await within(toastViewport).findByText("Ticket #10 status changed to in progress");
    expect(toast).toBeInTheDocument();
  });

  it("shows error toast when a ticket action fails", async () => {
    const userEvt = userEvent.setup();
    api.POST.mockResolvedValue({
      error: { detail: "Assignee is at capacity" },
      response: new Response(null, { status: 400 }),
    });

    renderWithRouter(
      <TicketDetail ticketId={10} user={TEST_ADMIN} onBack={() => {}} />,
      { user: TEST_ADMIN }
    );

    await screen.findByRole("heading", { name: /#10 · Infra/ });
    const select = await screen.findByRole("combobox", { name: "Assignee" });
    await userEvt.selectOptions(select, "4");
    await userEvt.click(screen.getByRole("button", { name: "Assign" }));

    const toastViewport = screen.getByTestId("toast-viewport");
    const toast = await within(toastViewport).findByText("Assignee is at capacity");
    expect(toast.closest("[role='alert']")).toBeInTheDocument();
  });

  it("shows success toast when a team is created", async () => {
    const userEvt = userEvent.setup();
    api.POST.mockResolvedValue({ data: { id: 2, name: "DevOps", is_active: true } });

    renderWithRouter(
      <TeamFormModal open={true} onClose={() => {}} />,
      { user: TEST_ADMIN }
    );

    await userEvt.type(screen.getByPlaceholderText("Team name (e.g., PHP)"), "DevOps");
    await userEvt.click(screen.getByRole("button", { name: "Create" }));

    const toastViewport = screen.getByTestId("toast-viewport");
    const toast = await within(toastViewport).findByText('Team "DevOps" created successfully');
    expect(toast).toBeInTheDocument();
  });

  it("shows success toast when a user role is changed", async () => {
    const userEvt = userEvent.setup();
    api.PATCH.mockResolvedValue({
      data: {
        id: 5,
        full_name: "Alice",
        email: "alice@example.com",
        role: "team_leader",
        is_active: true,
      },
    });

    renderWithRouter(
      <UserFormModal
        open={true}
        onClose={() => {}}
        user={{
          id: 5,
          full_name: "Alice",
          email: "alice@example.com",
          role: "team_member",
          team: { id: 10, name: "Support" },
          is_active: true,
        }}
      />,
      { user: TEST_ADMIN }
    );

    await userEvt.selectOptions(screen.getByLabelText("Role"), "team_leader");
    await userEvt.click(screen.getByRole("button", { name: "Save" }));

    const toastViewport = screen.getByTestId("toast-viewport");
    const toast = await within(toastViewport).findByText('User "Alice" role changed to team_leader');
    expect(toast).toBeInTheDocument();
  });

  it("shows success toast when a category approval flag is toggled", async () => {
    const userEvt = userEvent.setup();
    api.PATCH.mockResolvedValue({
      data: {
        id: 1,
        name: "Security",
        description: null,
        needs_approval: true,
        is_active: true,
      },
    });

    renderWithRouter(
      <CategoryFormModal
        open={true}
        onClose={() => {}}
        category={{
          id: 1,
          name: "Security",
          description: null,
          needs_approval: false,
          is_active: true,
        }}
      />,
      { user: TEST_ADMIN }
    );

    await userEvt.click(screen.getByRole("checkbox", { name: "Needs approval" }));
    await userEvt.click(screen.getByRole("button", { name: "Save" }));

    const toastViewport = screen.getByTestId("toast-viewport");
    const toast = await within(toastViewport).findByText('Category "Security" approval flag enabled');
    expect(toast).toBeInTheDocument();
  });
});
