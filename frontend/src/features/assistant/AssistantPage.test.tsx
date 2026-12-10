import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import AssistantPage from "./AssistantPage";
import { AuthContext, type AuthState } from "../../auth/AuthContext";
import { api } from "../../api/client";

// Mock the typed API client; each test installs the responses it needs.
vi.mock("../../api/client", () => ({
  api: {
    GET: vi.fn(),
    POST: vi.fn(),
    DELETE: vi.fn(),
  },
  errorDetail: vi.fn(async (_r, e) => String((e as { detail?: string }).detail ?? "error")),
}));

const user: AuthState["user"] = {
  id: 1,
  email: "u@example.com",
  full_name: "Test User",
  role: "team_member",
  is_active: true,
  team: null,
  created_at: "2026-12-10T00:00:00Z",
} as AuthState["user"];

function renderPage(path = "/assistant") {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <AuthContext.Provider value={{ user, loading: false } as AuthState}>
        <MemoryRouter initialEntries={[path]}>
          <Routes>
            <Route path="/assistant" element={<AssistantPage />} />
            <Route path="*" element={<div>Landing</div>} />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    </QueryClientProvider>,
  );
}

function mockThread(
  messages: { id: number; role: string; content: string; created_at: string }[],
  pending_action: unknown = null,
) {
  vi.mocked(api.GET).mockResolvedValue({
    data: { messages, pending_action },
    error: undefined,
  } as never);
}

describe("AssistantPage (feature 013, T028)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockThread([]);
  });

  it("renders the routed assistant view at /assistant with an empty thread", async () => {
    renderPage();
    expect(await screen.findByText(/ticket assistant/i)).toBeInTheDocument();
    expect(screen.getByPlaceholderText(/ask/i)).toBeInTheDocument();
  });

  it("re-loads the stored thread (refresh safety, FR-008)", async () => {
    mockThread([
      { id: 1, role: "user", content: "hello", created_at: "2026-12-10T00:00:00Z" },
      { id: 2, role: "assistant", content: "Hi! How can I help?", created_at: "2026-12-10T00:00:01Z" },
    ]);
    renderPage();
    expect(await screen.findByText("hello")).toBeInTheDocument();
    expect(screen.getByText("Hi! How can I help?")).toBeInTheDocument();
  });

  it("shows a working indicator while the send is in flight (FR-007)", async () => {
    let resolveSend: (v: unknown) => void = () => undefined;
    vi.mocked(api.POST).mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveSend = resolve;
        }),
    );
    renderPage();
    const input = await screen.findByPlaceholderText(/ask/i);
    await userEvent.type(input, "what is ticket 42?{enter}");

    expect(await screen.findByText(/thinking/i)).toBeInTheDocument();
    // After the send resolves, the thread query refetches — return the
    // persisted turn (mirrors backend invalidation behavior).
    mockThread([
      { id: 3, role: "user", content: "q", created_at: "2026-12-10T00:00:02Z" },
      { id: 4, role: "assistant", content: "It is open.", created_at: "2026-12-10T00:00:03Z" },
    ]);
    resolveSend({
      data: {
        user_message: { id: 3, role: "user", content: "q", created_at: "2026-12-10T00:00:02Z" },
        assistant_message: { id: 4, role: "assistant", content: "It is open.", created_at: "2026-12-10T00:00:03Z" },
        pending_action: null,
      },
    });
    await waitFor(() => expect(screen.queryByText(/thinking/i)).not.toBeInTheDocument());
    expect(await screen.findByText("It is open.")).toBeInTheDocument();
  });

  it("renders the exact pending-action draft for confirmation (FR-014)", async () => {
    mockThread(
      [],
      {
        kind: "add_comment",
        payload: { ticket_id: 42, body: "The fix is deployed.", is_question: false },
      },
    );
    renderPage();
    expect(await screen.findByText(/the fix is deployed\./i)).toBeInTheDocument();
    expect(screen.getByText(/ticket #42/i)).toBeInTheDocument();
  });

  it("surfaces the rate-limit message on 429 (FR-022)", async () => {
    vi.mocked(api.POST).mockResolvedValue({
      data: undefined,
      error: { detail: "Too many messages — please wait a moment and retry." },
      response: { status: 429 },
    } as never);
    renderPage();
    const input = await screen.findByPlaceholderText(/ask/i);
    await userEvent.type(input, "hi{enter}");
    expect(
      await screen.findByText(/too many messages/i),
    ).toBeInTheDocument();
  });

  it("surfaces the unavailable state on 503 (FR-019)", async () => {
    vi.mocked(api.POST).mockResolvedValue({
      data: undefined,
      error: { detail: "Ticket Assistant is not available in this environment." },
      response: { status: 503 },
    } as never);
    renderPage();
    const input = await screen.findByPlaceholderText(/ask/i);
    await userEvent.type(input, "hi{enter}");
    expect(
      await screen.findByText(/not available/i),
    ).toBeInTheDocument();
  });

  it("starts a new conversation via the New conversation affordance (FR-009)", async () => {
    // First GET (mount) returns the stored thread; every later GET (after
    // invalidation) returns the hard-deleted empty thread.
    vi.mocked(api.GET)
      .mockResolvedValueOnce({
        data: {
          messages: [
            { id: 1, role: "user", content: "old message", created_at: "2026-12-10T00:00:00Z" },
          ],
          pending_action: null,
        },
        error: undefined,
      } as never)
      .mockResolvedValue({ data: { messages: [], pending_action: null }, error: undefined } as never);
    vi.mocked(api.DELETE).mockResolvedValue({ data: undefined, error: undefined } as never);
    renderPage();
    expect(await screen.findByText("old message")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /new conversation/i }));
    await waitFor(() => expect(screen.queryByText("old message")).not.toBeInTheDocument());
    expect(api.DELETE).toHaveBeenCalled();
  });
});

describe("AssistantPage (feature 014, T013)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockThread([]);
    vi.mocked(api.GET).mockImplementation(async (path: never) => {
      // Categories lookup for the pending-action card display.
      if (String(path).includes("/api/categories")) {
        return {
          data: [{ id: 7, name: "IT Support", needs_approval: false, is_active: true }],
          error: undefined,
        } as never;
      }
      return { data: { messages: [], pending_action: null }, error: undefined } as never;
    });
  });

  it("shows an example-prompt empty state whose chips send the prompt", async () => {
    vi.mocked(api.GET).mockResolvedValue({
      data: { messages: [], pending_action: null },
      error: undefined,
    } as never);
    vi.mocked(api.POST).mockResolvedValue({
      data: {
        user_message: { id: 1, role: "user", content: "Show my open tickets", created_at: "2026-12-10T00:00:00Z" },
        assistant_message: { id: 2, role: "assistant", content: "ok", created_at: "2026-12-10T00:00:01Z" },
        pending_action: null,
      },
      error: undefined,
    } as never);
    renderPage();
    const chip = await screen.findByRole("button", { name: /show my open tickets/i });
    await userEvent.click(chip);
    await waitFor(() =>
      expect(api.POST).toHaveBeenCalledWith(
        "/api/assistant/messages",
        expect.objectContaining({ body: { content: "Show my open tickets" } }),
      ),
    );
  });

  it("renders message timestamps", async () => {
    mockThread([
      { id: 1, role: "user", content: "hello", created_at: "2026-12-10T08:30:00Z" },
      { id: 2, role: "assistant", content: "Hi!", created_at: "2026-12-10T08:30:05Z" },
    ]);
    renderPage();
    await screen.findByText("hello");
    const times = document.querySelectorAll("time");
    expect(times.length).toBeGreaterThanOrEqual(2);
    expect(times[0].getAttribute("datetime")).toBe("2026-12-10T08:30:00Z");
  });

  it("working indicator is polite live region (FR-007)", async () => {
    let resolveSend: (v: unknown) => void = () => undefined;
    vi.mocked(api.POST).mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveSend = resolve;
        }),
    );
    renderPage();
    const input = await screen.findByPlaceholderText(/ask/i);
    await userEvent.type(input, "hi{enter}");
    const indicator = await screen.findByText(/thinking/i);
    expect(indicator.closest("[aria-live='polite']")).not.toBeNull();
    resolveSend({
      data: {
        user_message: { id: 1, role: "user", content: "hi", created_at: "2026-12-10T00:00:00Z" },
        assistant_message: { id: 2, role: "assistant", content: "ok", created_at: "2026-12-10T00:00:01Z" },
        pending_action: null,
      },
    });
    await waitFor(() => expect(screen.queryByText(/thinking/i)).not.toBeInTheDocument());
  });

  it("auto-scrolls the thread to the newest message", async () => {
    const scrollSpy = vi.fn();
    Element.prototype.scrollIntoView = scrollSpy;
    mockThread([
      { id: 1, role: "user", content: "hello", created_at: "2026-12-10T00:00:00Z" },
      { id: 2, role: "assistant", content: "Hi!", created_at: "2026-12-10T00:00:01Z" },
    ]);
    renderPage();
    await screen.findByText("Hi!");
    await waitFor(() => expect(scrollSpy).toHaveBeenCalled());
  });

  it("card Confirm sends the deterministic 'confirm' message (FR-017)", async () => {
    vi.mocked(api.POST).mockResolvedValue({
      data: {
        user_message: { id: 1, role: "user", content: "confirm", created_at: "2026-12-10T00:00:00Z" },
        assistant_message: { id: 2, role: "assistant", content: "Done.", created_at: "2026-12-10T00:00:01Z" },
        pending_action: null,
      },
      error: undefined,
    } as never);
    const thread = {
      messages: [] as unknown[],
      pending_action: {
        kind: "create_ticket",
        payload: { description: "VPN login broken", category_id: 7, priority: "critical" },
      },
    };
    vi.mocked(api.GET).mockImplementation(async (path: never) => {
      if (String(path).includes("/api/categories")) {
        return {
          data: [{ id: 7, name: "IT Support", needs_approval: false, is_active: true }],
          error: undefined,
        } as never;
      }
      return { data: thread, error: undefined } as never;
    });
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: /confirm/i }));
    await waitFor(() =>
      expect(api.POST).toHaveBeenCalledWith(
        "/api/assistant/messages",
        expect.objectContaining({ body: { content: "confirm" } }),
      ),
    );
  });

  it("card Cancel sends the deterministic 'cancel' message (FR-017)", async () => {
    vi.mocked(api.POST).mockResolvedValue({
      data: {
        user_message: { id: 1, role: "user", content: "cancel", created_at: "2026-12-10T00:00:00Z" },
        assistant_message: { id: 2, role: "assistant", content: "Dropped.", created_at: "2026-12-10T00:00:01Z" },
        pending_action: null,
      },
      error: undefined,
    } as never);
    const thread = {
      messages: [] as unknown[],
      pending_action: {
        kind: "create_ticket",
        payload: { description: "VPN login broken", category_id: 7, priority: "critical" },
      },
    };
    vi.mocked(api.GET).mockImplementation(async (path: never) => {
      if (String(path).includes("/api/categories")) {
        return {
          data: [{ id: 7, name: "IT Support", needs_approval: false, is_active: true }],
          error: undefined,
        } as never;
      }
      return { data: thread, error: undefined } as never;
    });
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: /cancel/i }));
    await waitFor(() =>
      expect(api.POST).toHaveBeenCalledWith(
        "/api/assistant/messages",
        expect.objectContaining({ body: { content: "cancel" } }),
      ),
    );
  });
});
