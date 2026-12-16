import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

const api = vi.hoisted(() => ({
  GET: vi.fn(),
  POST: vi.fn(),
}));

vi.mock("../../api/client", () => ({
  api,
  errorDetail: async (_r: Response, body: unknown) =>
    (body as { detail?: string })?.detail ?? "Request failed",
}));

import { EscalationConfirmModal } from "./EscalationConfirmModal";
import type { components } from "../../api/schema";

type EscalationFlag = components["schemas"]["EscalationFlagOut"];

const FLAG: EscalationFlag = {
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

function renderModal(flag: EscalationFlag | null = FLAG, onClose = vi.fn()) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  const view = render(
    <QueryClientProvider client={client}>
      <EscalationConfirmModal flag={flag} onClose={onClose} />
    </QueryClientProvider>,
  );
  return { onClose, client, ...view };
}

beforeEach(() => {
  vi.clearAllMocks();
  api.POST.mockResolvedValue({
    data: { ticket_id: 42, previous_priority: "medium", new_priority: "high" },
  });
});

// --- T019: explicit confirmation gate (FR-005, SC-002, US2-3) --------------------------

describe("EscalationConfirmModal", () => {
  it("shows the ticket, current → suggested priority, reason, and provenance", () => {
    renderModal();
    expect(screen.getByText(/#42/)).toBeInTheDocument();
    // Both priorities appear (badges + reason text mentions "medium").
    expect(screen.getAllByText(/medium/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/high/).length).toBeGreaterThan(0);
    expect(screen.getByText(/no recent activity/i)).toBeInTheDocument();
    // Provenance: which evaluation produced the recommendation.
    expect(screen.getByText(/ai-enriched evaluation/i)).toBeInTheDocument();
    expect(screen.getByText(/Aging fast relative to its priority/)).toBeInTheDocument();
  });

  it("confirm sends exactly one apply mutation with the echoed recommendation (FR-005/SC-002)", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    renderModal(FLAG, onClose);

    await user.click(screen.getByTestId("confirm-escalate"));

    await waitFor(() => {
      expect(api.POST).toHaveBeenCalledTimes(1);
    });
    expect(api.POST).toHaveBeenCalledWith(
      "/api/escalation-flags/{ticket_id}/escalate",
      {
        params: { path: { ticket_id: 42 } },
        body: {
          risk_reason: "staleness",
          suggested_priority: "high",
          rationale: "Aging fast relative to its priority",
          evaluation_layer: "ai_enriched",
          model: null,
        },
      },
    );
    await waitFor(() => {
      expect(onClose).toHaveBeenCalled();
    });
  });

  it("cancel sends no request and leaves all state untouched (US2-3)", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    renderModal(FLAG, onClose);

    await user.click(screen.getByTestId("cancel-escalate"));

    expect(api.POST).not.toHaveBeenCalled();
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("Escape closes the modal without sending anything (US2-3)", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    renderModal(FLAG, onClose);

    await user.keyboard("{Escape}");

    expect(api.POST).not.toHaveBeenCalled();
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("a 409 conflict surfaces a calm inline message, not a crash", async () => {
    const user = userEvent.setup();
    api.POST.mockResolvedValue({
      error: { detail: "The ticket is already at the suggested priority" },
      data: null,
    });
    renderModal();

    await user.click(screen.getByTestId("confirm-escalate"));

    const message = await screen.findByTestId("escalation-conflict");
    expect(message).toHaveTextContent(/already at the suggested priority/i);
    expect(message.getAttribute("class")).not.toMatch(/red/);
    // The modal stays open — the leader can close it explicitly.
    expect(screen.getByTestId("confirm-escalate")).toBeInTheDocument();
  });

  it("renders nothing without a flag", () => {
    const { container } = renderModal(null);
    expect(container).toBeEmptyDOMElement();
  });
});
