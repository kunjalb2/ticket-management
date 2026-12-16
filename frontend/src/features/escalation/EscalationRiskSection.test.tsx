import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  GET: vi.fn(),
  POST: vi.fn(),
}));

vi.mock("../../api/client", () => ({
  api,
  errorDetail: async (_r: Response, body: unknown) =>
    (body as { detail?: string })?.detail ?? "Request failed",
}));

import { EscalationRiskSection } from "./EscalationRiskSection";
import { renderWithQuery } from "../../test-utils";
import type { components } from "../../api/schema";

type EscalationFlagsPayload = components["schemas"]["EscalationFlagsOut"];

const FLAG_STALE_MEDIUM: components["schemas"]["EscalationFlagOut"] = {
  ticket_id: 42,
  status: "in_progress",
  priority: "medium",
  risk_reason: "staleness",
  reason_text: "In progress 12 days at medium priority with no recent activity",
  entered_status_at: "2026-12-04T09:00:00Z",
  last_activity_at: "2026-12-04T09:00:00Z",
  awaiting_response: false,
  suggested_priority: "high",
  rationale: "Aging fast relative to its priority",
  evaluation_layer: "ai_enriched",
};

const FLAG_QUESTION_LOW: components["schemas"]["EscalationFlagOut"] = {
  ticket_id: 17,
  status: "open",
  priority: "low",
  risk_reason: "unanswered_question",
  reason_text: "An unanswered question on this ticket is awaiting a reply",
  entered_status_at: "2026-12-14T09:00:00Z",
  last_activity_at: "2026-12-14T09:00:00Z",
  awaiting_response: true,
  suggested_priority: "medium",
  evaluation_layer: "rule_based",
};

const FLAG_CRITICAL: components["schemas"]["EscalationFlagOut"] = {
  ticket_id: 9,
  status: "on_hold",
  priority: "critical",
  risk_reason: "staleness",
  reason_text: "On hold 6 days at critical priority with no recent activity",
  entered_status_at: "2026-12-10T09:00:00Z",
  last_activity_at: "2026-12-10T09:00:00Z",
  awaiting_response: false,
  evaluation_layer: "rule_based",
};

function payload(
  overrides: Partial<EscalationFlagsPayload> = {},
): EscalationFlagsPayload {
  return {
    flags: [FLAG_STALE_MEDIUM, FLAG_QUESTION_LOW],
    summary: { active: 2, applied: 1, dismissed: 1 },
    evaluation: { layer: "ai_enriched" },
    ...overrides,
  };
}

function mockGet(body: { data: EscalationFlagsPayload } | { error: unknown }) {
  api.GET.mockImplementation(async (path: string) =>
    path === "/api/escalation-flags" ? body : { data: null },
  );
}

function renderSection(userRole: "super_admin" | "team_leader" | "team_member" = "team_leader") {
  return renderWithQuery(<EscalationRiskSection />, {
    user: {
      id: 1,
      full_name: "Leader",
      email: "leader@example.com",
      role: userRole,
      team: null,
      is_active: true,
    },
  });
}

beforeEach(() => {
  vi.clearAllMocks();
  mockGet({ data: payload() });
});

// --- T013: flag rows, suggestion badge, calm states, SC-005 ---------------------------

describe("EscalationRiskSection", () => {
  it("renders flag rows with reason text, ticket link, and suggested priority badge", async () => {
    renderSection();
    const rows = await screen.findAllByTestId("escalation-flag");
    expect(rows).toHaveLength(2);
    expect(
      screen.getByText(/no recent activity/i),
    ).toBeInTheDocument();
    const link = screen.getByRole("link", { name: /#42/ });
    expect(link).toHaveAttribute("href", "/tickets/42");
    expect(screen.getAllByTestId("escalation-suggested-priority")[0]).toHaveTextContent(
      "high",
    );
  });

  it("critical-priority flag shows no suggestion and no escalate control (US2-4)", async () => {
    mockGet({
      data: payload({
        flags: [FLAG_CRITICAL],
        summary: { active: 1, applied: 0, dismissed: 0 },
      }),
    });
    renderSection();
    const row = await screen.findByTestId("escalation-flag");
    expect(row).toHaveAttribute("data-ticket-id", "9");
    expect(
      screen.queryByTestId("escalation-suggested-priority"),
    ).not.toBeInTheDocument();
    expect(screen.queryByTestId("escalate-button")).not.toBeInTheDocument();
  });

  it("degraded evaluation renders a calm in-section note and still lists flags — never an error banner (US1-5)", async () => {
    mockGet({
      data: payload({
        flags: [FLAG_STALE_MEDIUM],
        summary: { active: 1, applied: 0, dismissed: 0 },
        evaluation: { layer: "rule_based", reason: "unavailable" },
      }),
    });
    renderSection();
    const note = await screen.findByTestId("escalation-degraded");
    expect(note).toBeInTheDocument();
    expect(note.getAttribute("class")).not.toMatch(/red/);
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(await screen.findByTestId("escalation-flag")).toBeInTheDocument();
    // The AI-enriched phrasing is absent; template text stands in.
    expect(screen.getByText(/no recent activity/i)).toBeInTheDocument();
    expect(screen.queryByText(/Aging fast/)).not.toBeInTheDocument();
  });

  it("empty flags renders a calm no-at-risk state (US1-5)", async () => {
    mockGet({
      data: payload({
        flags: [],
        summary: { active: 0, applied: 0, dismissed: 0 },
      }),
    });
    renderSection();
    expect(await screen.findByTestId("escalation-empty")).toHaveTextContent(
      /no at-risk tickets/i,
    );
  });

  it("section is absent and the endpoint is never called for non-leader roles (SC-005)", async () => {
    renderSection("team_member");
    await waitFor(() => {
      expect(api.GET).not.toHaveBeenCalledWith("/api/escalation-flags");
    });
    // The only thing rendered is the shared toast viewport — no section.
    expect(screen.queryByTestId("escalation-section")).not.toBeInTheDocument();
  });
});

// --- T023: dismiss action ---------------------------------------------------------------

describe("EscalationRiskSection dismiss", () => {
  it("dismiss opens a lightweight confirm; confirming sends the mutation and the row disappears", async () => {
    const user = userEvent.setup();
    renderSection();
    await screen.findAllByTestId("escalation-flag");

    await user.click(screen.getAllByTestId("dismiss-button")[0]);
    const confirmModal = await screen.findByTestId("dismiss-confirm-modal");
    expect(confirmModal).toBeInTheDocument();

    // Cancel first sends nothing.
    await user.click(screen.getByTestId("dismiss-cancel"));
    expect(api.POST).not.toHaveBeenCalled();

    // Reopen and confirm — the refetched payload is mocked up-front so the
    // invalidation refetch observes the flag gone.
    api.POST.mockResolvedValue({
      data: { ticket_id: 42, risk_reason: "staleness" },
    });
    mockGet({
      data: payload({
        flags: [FLAG_QUESTION_LOW],
        summary: { active: 1, applied: 1, dismissed: 2 },
      }),
    });
    await user.click(screen.getAllByTestId("dismiss-button")[0]);
    await user.click(await screen.findByTestId("dismiss-confirm"));
    await waitFor(() => {
      expect(api.POST).toHaveBeenCalledWith(
        "/api/escalation-flags/{ticket_id}/dismiss",
        expect.objectContaining({ params: { path: { ticket_id: 42 } } }),
      );
    });
    await waitFor(() => {
      const rows = screen.getAllByTestId("escalation-flag");
      expect(rows).toHaveLength(1);
      expect(rows[0]).toHaveAttribute("data-ticket-id", "17");
    });
  });
});

// --- T025: summary strip ---------------------------------------------------------------

describe("EscalationRiskSection summary strip", () => {
  it("renders active/applied/dismissed counts with stable accessible labels", async () => {
    renderSection();
    await screen.findByTestId("escalation-summary");
    expect(screen.getByTestId("escalation-summary-active")).toHaveTextContent("2");
    expect(screen.getByTestId("escalation-summary-applied")).toHaveTextContent("1");
    expect(screen.getByTestId("escalation-summary-dismissed")).toHaveTextContent("1");
    expect(
      screen.getByRole("heading", { name: /escalation risk/i }),
    ).toBeInTheDocument();
  });

  it("counts update after apply/dismiss mutations (invalidation refetch)", async () => {
    const user = userEvent.setup();
    renderSection();
    await screen.findAllByTestId("escalation-flag");

    api.POST.mockResolvedValue({
      data: { ticket_id: 42, risk_reason: "staleness" },
    });
    mockGet({
      data: payload({
        flags: [FLAG_QUESTION_LOW],
        summary: { active: 1, applied: 1, dismissed: 2 },
      }),
    });

    await user.click(screen.getAllByTestId("dismiss-button")[0]);
    await user.click(await screen.findByTestId("dismiss-confirm"));
    await waitFor(() => {
      expect(api.POST).toHaveBeenCalled();
    });
    await waitFor(() => {
      expect(screen.getByTestId("escalation-summary-dismissed")).toHaveTextContent(
        "2",
      );
      expect(screen.getByTestId("escalation-summary-active")).toHaveTextContent("1");
    });
  });
});
