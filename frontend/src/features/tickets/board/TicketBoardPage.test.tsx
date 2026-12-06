import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useLocation } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  GET: vi.fn(),
  POST: vi.fn(),
  PATCH: vi.fn(),
  DELETE: vi.fn(),
}));

vi.mock("../../../api/client", () => ({
  api,
  errorDetail: async (_r: Response, body: unknown) =>
    (body as { detail?: string })?.detail ?? "Request failed",
}));

import TicketBoardPage from "./TicketBoardPage";
import { renderWithRouter } from "../../../test-utils";
import type { UserPublic } from "../../../api/client";

/** A Support team member (draggable board variant, research D2). */
const SUPPORT_USER: UserPublic = {
  id: 7,
  full_name: "Sam Support",
  email: "sam@example.com",
  role: "team_member",
  team: { id: 1, name: "Support" },
  is_active: true,
};

/** A regular member of another team (read-only board variant). */
const REGULAR_USER: UserPublic = {
  id: 8,
  full_name: "Casey Creator",
  email: "casey@example.com",
  role: "team_member",
  team: { id: 2, name: "Operations" },
  is_active: true,
};

const CREATOR = { id: 8, full_name: "Casey Creator", role: "team_member" };

function ticket(overrides: Record<string, unknown>) {
  return {
    id: 1,
    category: { id: 2, name: "Infra Issue", needs_approval: false },
    description: "A ticket",
    priority: "high",
    status: "open",
    created_by: CREATOR,
    assigned_to: { id: 7, full_name: "Sam Support", role: "team_member" },
    rejection_reason: null,
    awaiting_response: false,
    created_at: "2026-11-01T10:00:00",
    updated_at: "2026-11-01T10:00:00",
    ...overrides,
  };
}

/** Board fixture: one ticket per column plus a pending_approval stray. */
const BOARD_TICKETS = [
  ticket({ id: 101, description: "Open ticket", status: "open", priority: "low" }),
  ticket({
    id: 102,
    description: "In progress ticket",
    status: "in_progress",
    priority: "critical",
    awaiting_response: true,
  }),
  ticket({ id: 103, description: "On hold ticket", status: "on_hold" }),
  ticket({ id: 104, description: "Done ticket", status: "done" }),
  ticket({
    id: 105,
    description: "Awaiting approval",
    status: "pending_approval",
    assigned_to: null,
  }),
  ticket({
    id: 106,
    description: "Rejected ticket",
    status: "rejected",
    assigned_to: null,
    rejection_reason: "Duplicate",
  }),
];

/** Mutable server state — POST mutations update it so invalidated refetches
 * (real backend behavior) return the moved card in its new column. */
let serverTickets: ReturnType<typeof ticket>[];

beforeEach(() => {
  vi.resetAllMocks();
  serverTickets = BOARD_TICKETS.map((t) => ({ ...t }));
  api.GET.mockImplementation(async (path: string) => {
    if (path === "/api/tickets") return { data: serverTickets };
    return { data: [] };
  });
  api.POST.mockImplementation(
    async (
      _path: string,
      init?: {
        params?: { path?: { ticket_id?: number } };
        body?: { to_status?: string };
      }
    ) => {
      const id = init?.params?.path?.ticket_id;
      const to = init?.body?.to_status;
      if (id !== undefined && to) {
        serverTickets = serverTickets.map((t) =>
          t.id === id ? { ...t, status: to } : t
        );
      }
      return { data: {}, error: undefined };
    }
  );
});

/** Pin geometry so dnd-kit's keyboard sensor can resolve drop targets. */
function mockRect(el: Element, box: { left: number; top: number; width: number; height: number }) {
  el.getBoundingClientRect = () =>
    ({
      x: box.left,
      y: box.top,
      left: box.left,
      top: box.top,
      right: box.left + box.width,
      bottom: box.top + box.height,
      width: box.width,
      height: box.height,
      toJSON: () => ({}),
    }) as DOMRect;
}

function mockBoardGeometry() {
  const columns: Record<string, { left: number; width: number }> = {
    open: { left: 0, width: 250 },
    in_progress: { left: 250, width: 250 },
    on_hold: { left: 500, width: 250 },
    done: { left: 750, width: 250 },
  };
  document.querySelectorAll("[data-board-column]").forEach((el) => {
    const status = el.getAttribute("data-board-column")!;
    if (columns[status]) {
      mockRect(el, { ...columns[status], top: 0, height: 600 });
    }
  });
  document.querySelectorAll("[data-ticket-card]").forEach((el) => {
    mockRect(el, { left: 100, top: 100, width: 150, height: 60 });
  });
}

/**
 * Keyboard drag (dnd-kit KeyboardSensor semantics): Space keydown on the
 * focused card lifts it; arrow keydowns move the virtual center 25px each
 * (the sensor attaches its document listener in a setTimeout, so yield
 * first); a second Space keydown drops.
 */
async function keyboardDrag(cardId: number, presses: number) {
  mockBoardGeometry();
  const card = document.querySelector(`[data-ticket-card="${cardId}"]`);
  expect(card).not.toBeNull();
  card!.dispatchEvent(
    new KeyboardEvent("keydown", { key: " ", code: "Space", bubbles: true })
  );
  await new Promise((r) => setTimeout(r, 10));
  for (let i = 0; i < presses; i++) {
    document.dispatchEvent(
      new KeyboardEvent("keydown", { key: "ArrowRight", code: "ArrowRight", bubbles: true })
    );
    await new Promise((r) => setTimeout(r, 2));
  }
  card!.dispatchEvent(
    new KeyboardEvent("keydown", { key: " ", code: "Space", bubbles: true })
  );
  await waitFor(() => {
    expect(api.POST).toHaveBeenCalled();
  });
}

describe("TicketBoardPage — Support variant (US1)", () => {
  function renderSupportBoard() {
    return renderWithRouter(<TicketBoardPage />, {
      route: "/tickets/board",
      user: SUPPORT_USER,
    });
  }

  it("renders exactly the four actionable columns with counts", async () => {
    renderSupportBoard();
    for (const status of ["open", "in_progress", "on_hold", "done"]) {
      const column = await screen.findByTestId(`board-column-${status}`);
      expect(column).toBeInTheDocument();
    }
    expect(screen.queryByTestId("board-column-pending_approval")).toBeNull();
    expect(screen.queryByTestId("board-column-rejected")).toBeNull();
    expect(await within(await screen.findByTestId("board-column-open")).findByTestId("ticket-card-101")).toBeInTheDocument();
    expect(within(screen.getByTestId("board-column-open")).getByText("1")).toBeInTheDocument();
    expect(within(screen.getByTestId("board-column-in_progress")).getByText("1")).toBeInTheDocument();
  });

  it("queries only the current user's assigned tickets", async () => {
    renderSupportBoard();
    await waitFor(() => expect(api.GET).toHaveBeenCalled());
    const call = api.GET.mock.calls.find(([path]) => path === "/api/tickets");
    expect(call).toBeDefined();
    const query = call![1]?.params?.query ?? {};
    expect(query.assigned_to).toBe(SUPPORT_USER.id);
  });

  it("keeps pending_approval and rejected tickets off the board", async () => {
    renderSupportBoard();
    await screen.findByTestId("ticket-card-101");
    expect(screen.queryByTestId("ticket-card-105")).toBeNull();
    expect(screen.queryByTestId("ticket-card-106")).toBeNull();
  });

  it("renders card id, title, priority badge, assignee name and the unanswered-question indicator", async () => {
    renderSupportBoard();
    const card = await screen.findByTestId("ticket-card-102");
    expect(card).toHaveTextContent("#102");
    expect(card).toHaveTextContent("In progress ticket");
    expect(within(card).getByText("Critical")).toBeInTheDocument();
    expect(within(card).getByText("Sam Support")).toBeInTheDocument();
    expect(within(card).getByTestId("awaiting-response-indicator")).toBeInTheDocument();
  });

  it("drops a card into a legal column and calls the mutation with source board + success toast", async () => {
    renderSupportBoard();
    // Card center starts at x=175 (open); 20 × 25px arrow presses land it
    // closest to the on_hold column center (x=625).
    await screen.findByTestId("ticket-card-102");
    await keyboardDrag(102, 20);
    expect(api.POST).toHaveBeenCalledWith(
      "/api/tickets/{ticket_id}/status",
      expect.objectContaining({
        params: { path: { ticket_id: 102 } },
        body: expect.objectContaining({ to_status: "on_hold", source: "board" }),
      })
    );
    const viewport = await screen.findByTestId("toast-viewport");
    await waitFor(() => {
      expect(viewport).toHaveTextContent("Ticket status updated");
    });
    // Card moved optimistically into the target column.
    expect(
      within(screen.getByTestId("board-column-on_hold")).getByTestId("ticket-card-102")
    ).toBeInTheDocument();
  });

  it("reverts the card and shows the server detail on mutation error", async () => {
    api.POST.mockResolvedValue({
      data: null,
      error: { detail: "Illegal transition — legal next status: on_hold, done" },
    });
    renderSupportBoard();
    await screen.findByTestId("ticket-card-102");
    await keyboardDrag(102, 20);
    // Card is back in its origin column.
    expect(
      within(screen.getByTestId("board-column-in_progress")).getByTestId("ticket-card-102")
    ).toBeInTheDocument();
    expect(
      within(screen.getByTestId("board-column-on_hold")).queryByTestId("ticket-card-102")
    ).toBeNull();
    expect(
      await screen.findByText(/legal next status/i)
    ).toBeInTheDocument();
  });

  it("issues no request for a same-column drop", async () => {
    renderSupportBoard();
    await screen.findByTestId("ticket-card-102");
    mockBoardGeometry();
    const card = document.querySelector('[data-ticket-card="102"]')!;
    card.dispatchEvent(
      new KeyboardEvent("keydown", { key: " ", code: "Space", bubbles: true })
    );
    await new Promise((r) => setTimeout(r, 10));
    // 5 × 25px keeps the dragged center closest to in_progress (250..500) —
    // a same-column drop.
    for (let i = 0; i < 5; i++) {
      document.dispatchEvent(
        new KeyboardEvent("keydown", { key: "ArrowRight", code: "ArrowRight", bubbles: true })
      );
    }
    card.dispatchEvent(
      new KeyboardEvent("keydown", { key: " ", code: "Space", bubbles: true })
    );
    await new Promise((r) => setTimeout(r, 50));
    expect(api.POST).not.toHaveBeenCalled();
  });

  it("renders the board directly at the /tickets/board route", async () => {
    renderWithRouter(<TicketBoardPage />, {
      route: "/tickets/board",
      user: SUPPORT_USER,
    });
    expect(await screen.findByTestId("board-column-open")).toBeInTheDocument();
  });
});

describe("TicketBoardPage — Member variant (US2)", () => {
  function renderMemberBoard() {
    return renderWithRouter(<TicketBoardPage />, {
      route: "/tickets/board",
      user: REGULAR_USER,
    });
  }

  const MEMBER_TICKETS = [
    ticket({
      id: 201,
      description: "Mine, pending",
      status: "pending_approval",
      created_by: { id: 8, full_name: "Casey Creator", role: "team_member" },
      assigned_to: { id: 7, full_name: "Sam Support", role: "team_member" },
    }),
    ticket({
      id: 202,
      description: "Mine, done",
      status: "done",
      created_by: { id: 8, full_name: "Casey Creator", role: "team_member" },
    }),
    ticket({
      id: 203,
      description: "Mine, rejected",
      status: "rejected",
      created_by: { id: 8, full_name: "Casey Creator", role: "team_member" },
      rejection_reason: "Duplicate",
    }),
    // Someone else's ticket — must NOT appear even in the payload.
    ticket({
      id: 204,
      description: "Not mine",
      status: "open",
      created_by: { id: 99, full_name: "Other Person", role: "team_member" },
    }),
  ];

  it("renders six ordered columns including pending_approval and rejected", async () => {
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/tickets") return { data: MEMBER_TICKETS };
      return { data: [] };
    });
    renderMemberBoard();
    const expected = [
      "pending_approval",
      "open",
      "in_progress",
      "on_hold",
      "done",
      "rejected",
    ];
    const columns: HTMLElement[] = [];
    for (const status of expected) {
      columns.push(await screen.findByTestId(`board-column-${status}`));
    }
    const tops = columns.map((c) => c.getBoundingClientRect().left);
    expect([...tops].sort((a, b) => a - b)).toEqual(tops);
  });

  it("queries tickets created by the current user", async () => {
    renderMemberBoard();
    await waitFor(() => expect(api.GET).toHaveBeenCalled());
    const call = api.GET.mock.calls.find(([path]) => path === "/api/tickets");
    expect(call![1]?.params?.query ?? {}).toMatchObject({
      created_by: REGULAR_USER.id,
    });
  });

  it("shows only tickets the current user raised, with counts matching cards", async () => {
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/tickets") return { data: MEMBER_TICKETS };
      return { data: [] };
    });
    renderMemberBoard();
    expect(await screen.findByTestId("ticket-card-201")).toBeInTheDocument();
    expect(screen.getByTestId("ticket-card-202")).toBeInTheDocument();
    expect(screen.getByTestId("ticket-card-203")).toBeInTheDocument();
    // Someone else's ticket is never rendered.
    expect(screen.queryByTestId("ticket-card-204")).toBeNull();
    const done = screen.getByTestId("board-column-done");
    expect(within(done).getByText("1")).toBeInTheDocument();
  });

  it("registers no drag sources or droppables — cards are not draggable", async () => {
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/tickets") return { data: MEMBER_TICKETS };
      return { data: [] };
    });
    renderMemberBoard();
    const card = await screen.findByTestId("ticket-card-202");
    expect(card.getAttribute("aria-roledescription")).toBeNull();
    expect(card.getAttribute("aria-describedby")).toBeNull();
    // No droppable registered anywhere.
    expect(
      screen.queryByTestId("board-column-done")?.getAttribute("data-droppable")
    ).toBeNull();
  });

  it("navigates to the ticket detail on card click", async () => {
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/tickets") return { data: MEMBER_TICKETS };
      return { data: [] };
    });
    let currentPath = "";
    const LocationProbe = () => {
      const location = useLocation();
      currentPath = location.pathname;
      return null;
    };
    renderWithRouter(
      <>
        <TicketBoardPage />
        <LocationProbe />
      </>,
      { route: "/tickets/board", user: REGULAR_USER }
    );
    const card = await screen.findByTestId("ticket-card-202");
    await userEvent.click(card);
    await waitFor(() => {
      expect(currentPath).toBe("/tickets/202");
    });
  });
});

describe("TicketBoardPage — Usability & consistency (US3)", () => {
  function renderSupportBoard() {
    return renderWithRouter(<TicketBoardPage />, {
      route: "/tickets/board",
      user: SUPPORT_USER,
    });
  }

  it("uses a horizontal-scroll flex row with columns in fixed left-to-right order", async () => {
    renderSupportBoard();
    const container = await screen.findByTestId("board-container");
    // Horizontal overflow on narrow screens — columns scroll, never stack
    // (FR-018: assert layout classes, not pixel widths).
    expect(container.className).toContain("flex");
    expect(container.className).toContain("overflow-x-auto");
    // Fixed-width, non-shrinking columns (no reflow stacking).
    const columns = Array.from(
      container.querySelectorAll("[data-board-column]")
    );
    const order = columns.map((c) => c.getAttribute("data-board-column"));
    expect(order).toEqual(["open", "in_progress", "on_hold", "done"]);
    for (const column of columns) {
      expect(column.className).toContain("flex-none");
      expect(column.className).toContain("w-72");
    }
  });

  it("exposes keyboard-focusable drag handles with accessible instructions, and keyboard drag triggers the same mutation (FR-019/SC-006)", async () => {
    renderSupportBoard();
    const card = await screen.findByTestId("ticket-card-102");
    // dnd-kit's draggable attributes: focusable, exposed as a button with a
    // drag role description and instructions via aria-describedby.
    expect(card.getAttribute("tabindex")).toBe("0");
    expect(card.getAttribute("role")).toBe("button");
    expect(card.getAttribute("aria-roledescription")).toMatch(
      /draggable|sortable/i
    );
    expect(card.getAttribute("aria-describedby")).not.toBeNull();
    // The board publishes screen-reader drag instructions.
    expect(
      screen.getByText(/to pick up a ticket, press space/i)
    ).toBeInTheDocument();
    // Full keyboard path performs the same mutation as pointer drag.
    await keyboardDrag(102, 20);
    expect(api.POST).toHaveBeenCalledWith(
      "/api/tickets/{ticket_id}/status",
      expect.objectContaining({
        params: { path: { ticket_id: 102 } },
        body: expect.objectContaining({ to_status: "on_hold", source: "board" }),
      })
    );
  });

  it("renders the EmptyState in empty columns (FR-020)", async () => {
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/tickets") {
        return { data: [ticket({ id: 104, status: "done" })] };
      }
      return { data: [] };
    });
    renderSupportBoard();
    const openColumn = await screen.findByTestId("board-column-open");
    expect(within(openColumn).getByText("Nothing Open")).toBeInTheDocument();
    expect(within(openColumn).getByText(/no tickets in this column/i)).toBeInTheDocument();
    // Non-empty columns do not show it.
    const doneColumn = screen.getByTestId("board-column-done");
    expect(within(doneColumn).getByTestId("ticket-card-104")).toBeInTheDocument();
    expect(within(doneColumn).queryByText("Nothing Done")).toBeNull();
  });

  it("mounts the full board at /tickets/board with no client-side tab state (Principle VIII gate 6)", async () => {
    renderSupportBoard();
    // Fresh deep-link mount: every column and every card is present without
    // any interaction or stored view state.
    for (const status of ["open", "in_progress", "on_hold", "done"]) {
      await screen.findByTestId(`board-column-${status}`);
    }
    expect(screen.getByTestId("ticket-card-101")).toBeInTheDocument();
    expect(screen.getByTestId("ticket-card-102")).toBeInTheDocument();
    expect(screen.getByTestId("ticket-card-103")).toBeInTheDocument();
    expect(screen.getByTestId("ticket-card-104")).toBeInTheDocument();
  });
});
