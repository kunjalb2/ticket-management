import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { PendingActionCard } from "./PendingActionCard";
import { api } from "../../api/client";

// Mock the typed API client (categories lookup for the draft display).
vi.mock("../../api/client", () => ({
  api: {
    GET: vi.fn(),
    POST: vi.fn(),
    DELETE: vi.fn(),
  },
  errorDetail: vi.fn(async (_r, e) => String((e as { detail?: string }).detail ?? "error")),
}));

function renderCard(
  pendingAction: unknown,
  handlers: { onConfirm?: () => void; onCancel?: () => void } = {},
) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <PendingActionCard
        pendingAction={pendingAction as never}
        onConfirm={handlers.onConfirm ?? (() => undefined)}
        onCancel={handlers.onCancel ?? (() => undefined)}
      />
    </QueryClientProvider>,
  );
}

const ticketDraft = {
  kind: "create_ticket",
  payload: {
    description: "Unable to login to client CRM even on VPN — blocked from work.",
    category_id: 7,
    priority: "critical",
  },
};

const commentDraft = {
  kind: "add_comment",
  payload: {
    ticket_id: 42,
    body: "I restarted the VPN and it still fails.",
    is_question: true,
  },
};

describe("PendingActionCard (feature 014, T012)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(api.GET).mockResolvedValue({
      data: [{ id: 7, name: "IT Support", needs_approval: false, is_active: true }],
      error: undefined,
    } as never);
  });

  it("renders every field of a ticket draft: description, category name, priority", async () => {
    renderCard(ticketDraft);
    expect(
      await screen.findByText(/unable to login to client crm/i),
    ).toBeInTheDocument();
    expect(await screen.findByText("IT Support")).toBeInTheDocument();
    expect(screen.getByText(/critical/i)).toBeInTheDocument();
  });

  it("falls back to 'Category #<id>' when the category name is unavailable", async () => {
    vi.mocked(api.GET).mockResolvedValue({ data: [], error: undefined } as never);
    renderCard(ticketDraft);
    expect(await screen.findByText(/category #7/i)).toBeInTheDocument();
  });

  it("renders every field of a comment draft: ticket number, body, question flag", async () => {
    renderCard(commentDraft);
    expect(await screen.findByText(/ticket #42/i)).toBeInTheDocument();
    expect(screen.getByText(/restarted the vpn/i)).toBeInTheDocument();
    expect(screen.getByText(/question/i)).toBeInTheDocument();
  });

  it("Confirm click invokes onConfirm", async () => {
    const onConfirm = vi.fn();
    renderCard(ticketDraft, { onConfirm });
    await userEvent.click(await screen.findByRole("button", { name: /confirm/i }));
    expect(onConfirm).toHaveBeenCalledTimes(1);
  });

  it("Cancel click invokes onCancel", async () => {
    const onCancel = vi.fn();
    renderCard(ticketDraft, { onCancel });
    await userEvent.click(await screen.findByRole("button", { name: /cancel/i }));
    expect(onCancel).toHaveBeenCalledTimes(1);
  });
});
