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

import ApprovalsQueue from "./ApprovalsQueue";
import { renderWithRouter } from "../../test-utils";

const PENDING_TICKET = {
  id: 12,
  description: "Requesting new cloud license",
  priority: "high",
  status: "pending_approval",
  category: { id: 3, name: "Licensing", needs_approval: true },
  created_by: { id: 4, full_name: "Dev User", role: "team_member" },
  assigned_to: null,
  rejection_reason: null,
  created_at: "2026-11-01T12:00:00",
};

describe("ApprovalsQueue", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/tickets") {
        return { data: [PENDING_TICKET] };
      }
      if (path === "/api/teams") {
        return { data: [{ id: 1, name: "Support" }] };
      }
      return { data: [] };
    });
  });

  it("renders pending approval ticket with no stacked forms initially", async () => {
    renderWithRouter(<ApprovalsQueue />);
    expect(await screen.findByText("Requesting new cloud license")).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.queryByPlaceholderText(/reason/i)).not.toBeInTheDocument();
  });

  it("approve opens confirmation modal dialog", async () => {
    const user = userEvent.setup();
    api.POST.mockResolvedValue({ data: { ...PENDING_TICKET, status: "open" } });

    renderWithRouter(<ApprovalsQueue />);
    const approveBtn = await screen.findByRole("button", { name: "Approve" });
    await user.click(approveBtn);

    const dialog = screen.getByRole("dialog");
    expect(dialog).toBeInTheDocument();
    expect(screen.getByText(/confirm approval/i)).toBeInTheDocument();

    const confirmBtn = screen.getByRole("button", { name: /confirm/i });
    await user.click(confirmBtn);

    await waitFor(() => {
      expect(api.POST).toHaveBeenCalledWith("/api/tickets/{ticket_id}/approve", {
        params: { path: { ticket_id: 12 } },
      });
    });
  });

  it("reject opens confirmation modal dialog and preserves comment on error", async () => {
    const user = userEvent.setup();
    api.POST.mockResolvedValue({
      data: null,
      error: { detail: "Failed to reject ticket" },
      response: new Response("", { status: 400 }),
    });

    renderWithRouter(<ApprovalsQueue />);
    const rejectBtn = await screen.findByRole("button", { name: /reject/i });
    await user.click(rejectBtn);

    const dialog = screen.getByRole("dialog");
    expect(dialog).toBeInTheDocument();

    const reasonInput = screen.getByPlaceholderText(/reason/i);
    await user.type(reasonInput, "Not approved by management");

    const confirmBtn = screen.getByRole("button", { name: /confirm/i });
    await user.click(confirmBtn);

    await waitFor(() => {
      expect(api.POST).toHaveBeenCalledWith("/api/tickets/{ticket_id}/reject", {
        params: { path: { ticket_id: 12 } },
        body: { reason: "Not approved by management" },
      });
    });

    // Dialog stays open and comment preserved on error
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByPlaceholderText(/reason/i)).toHaveValue("Not approved by management");
  });
});
