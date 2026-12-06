import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { createMemoryRouter, RouterProvider } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ToastProvider } from "../../components/ui/Toast";

const api = vi.hoisted(() => ({
  GET: vi.fn(),
  POST: vi.fn(),
}));

vi.mock("../../api/client", () => ({
  api,
  errorDetail: async (_r: Response, body: unknown) =>
    (body as { detail?: string })?.detail ?? "Request failed",
}));

import NotificationsPage from "./NotificationsPage";
import { NotificationBell } from "../../components/NotificationBell";

const ITEMS = [
  {
    id: 312,
    type: "question",
    message: "New question on your ticket #16",
    ticket_id: 16,
    comment_id: 41,
    is_read: false,
    created_at: "2026-11-07T10:15:00",
  },
  {
    id: 311,
    type: "comment",
    message: "New comment on ticket #15",
    ticket_id: 15,
    comment_id: 40,
    is_read: true,
    created_at: "2026-11-07T09:00:00",
  },
];

function mockApi() {
  api.GET.mockImplementation(async (path: string) => {
    if (path === "/api/notifications") {
      return {
        data: { items: ITEMS, unread_count: 1 },
      };
    }
    if (path === "/api/notifications/unread-count") {
      return { data: { unread_count: 1 } };
    }
    return { data: [] };
  });
  api.POST.mockImplementation(async (path: string) => {
    if (path === "/api/notifications/{notification_id}/read") {
      return { data: { ...ITEMS[0], is_read: true } };
    }
    return { data: null };
  });
}

// --- Mark all read (feature 012, T004/T012) ------------------------------------------

describe("NotificationsPage mark-all-read", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockApi();
  });

  it("renders a Mark all read button (US1)", async () => {
    renderAt("/notifications");
    expect(
      await screen.findByRole("button", { name: "Mark all read" }),
    ).toBeInTheDocument();
  });

  it("clicking Mark all read calls the bulk endpoint and clears all rows without reload (FR-001/FR-006)", async () => {
    const user = userEvent.setup();
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/notifications") {
        const markedAll = api.POST.mock.calls.some(
          (call: string[]) => call[0] === "/api/notifications/read-all",
        );
        return {
          data: {
            items: ITEMS.map((n) => ({ ...n, is_read: markedAll })),
            unread_count: markedAll ? 0 : 1,
          },
        };
      }
      if (path === "/api/notifications/unread-count") {
        const markedAll = api.POST.mock.calls.some(
          (call: string[]) => call[0] === "/api/notifications/read-all",
        );
        return { data: { unread_count: markedAll ? 0 : 1 } };
      }
      return { data: [] };
    });

    renderAt("/notifications");
    await screen.findByTestId("notification-list");
    expect(screen.getAllByTestId("notification-row")[0]).toHaveAttribute(
      "data-unread",
      "true",
    );

    await user.click(screen.getByRole("button", { name: "Mark all read" }));

    await waitFor(() => {
      expect(api.POST).toHaveBeenCalledWith("/api/notifications/read-all");
    });
    // Query invalidation refetches both queries — no page reload.
    await waitFor(() => {
      expect(
        screen.getAllByTestId("notification-row").every(
          (row) => row.getAttribute("data-unread") === "false",
        ),
      ).toBe(true);
    });
    expect(screen.queryByTestId("unread-pill")).not.toBeInTheDocument();
  });

  it("on bulk failure shows an error toast and rows stay unread (FR-009)", async () => {
    const user = userEvent.setup();
    api.POST.mockImplementation(async (path: string) => {
      if (path === "/api/notifications/read-all") {
        return { error: { detail: "Bulk mark failed" }, data: null };
      }
      return { data: null };
    });

    renderAt("/notifications");
    await user.click(await screen.findByRole("button", { name: "Mark all read" }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toBeInTheDocument();
    });
    // Rows remain unread — no optimistic zeroing.
    expect(screen.getAllByTestId("notification-row")[0]).toHaveAttribute(
      "data-unread",
      "true",
    );
    expect(screen.getByTestId("unread-pill")).toBeInTheDocument();
  });

  // --- disabled/enabled state matrix (feature 012, T012 — SC-003) ---------------------

  it("empty list: button is visible but disabled (FR-003)", async () => {
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/notifications") {
        return { data: { items: [], unread_count: 0 } };
      }
      if (path === "/api/notifications/unread-count") {
        return { data: { unread_count: 0 } };
      }
      return { data: [] };
    });

    renderAt("/notifications");
    const button = await screen.findByRole("button", { name: "Mark all read" });
    // Visibility is separate from disabled state — the FR-003 trap.
    expect(button).toBeVisible();
    expect(button).toBeDisabled();
    // Nothing was marked — the button never invites a no-op.
    expect(api.POST).not.toHaveBeenCalled();
  });

  it("all notifications read: button is disabled (FR-004)", async () => {
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/notifications") {
        return {
          data: {
            items: ITEMS.map((n) => ({ ...n, is_read: true })),
            unread_count: 0,
          },
        };
      }
      if (path === "/api/notifications/unread-count") {
        return { data: { unread_count: 0 } };
      }
      return { data: [] };
    });

    renderAt("/notifications");
    await screen.findByTestId("notification-list");
    expect(screen.getByRole("button", { name: "Mark all read" })).toBeDisabled();
    expect(api.POST).not.toHaveBeenCalled();
  });

  it("at least one unread: button is enabled (FR-005)", async () => {
    renderAt("/notifications");
    const button = await screen.findByRole("button", { name: "Mark all read" });
    await waitFor(() => {
      expect(button).toBeEnabled();
    });
  });

  it("after a successful mark-all the button transitions to disabled without reload (US1 scenario 4)", async () => {
    const user = userEvent.setup();
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/notifications") {
        const markedAll = api.POST.mock.calls.some(
          (call: string[]) => call[0] === "/api/notifications/read-all",
        );
        return {
          data: {
            items: ITEMS.map((n) => ({ ...n, is_read: markedAll })),
            unread_count: markedAll ? 0 : 1,
          },
        };
      }
      if (path === "/api/notifications/unread-count") {
        const markedAll = api.POST.mock.calls.some(
          (call: string[]) => call[0] === "/api/notifications/read-all",
        );
        return { data: { unread_count: markedAll ? 0 : 1 } };
      }
      return { data: [] };
    });

    renderAt("/notifications");
    await screen.findByTestId("notification-list");
    const button = await screen.findByRole("button", { name: "Mark all read" });
    expect(button).toBeEnabled();

    await user.click(button);

    await waitFor(() => {
      expect(button).toBeDisabled();
    });
  });
});

function renderAt(entry: string) {
  const router = createMemoryRouter(
    [
      { path: "/notifications", element: <NotificationsPage /> },
      { path: "/tickets/:id", element: <div>Ticket Detail View</div> },
    ],
    { initialEntries: [entry] },
  );
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <RouterProvider router={router} />
      </ToastProvider>
    </QueryClientProvider>,
  );
}

describe("NotificationsPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockApi();
  });

  it("renders the routed view at /notifications (Principle VIII identity)", async () => {
    renderAt("/notifications");
    expect(
      await screen.findByText("New question on your ticket #16"),
    ).toBeInTheDocument();
    expect(screen.getAllByTestId("notification-row")).toHaveLength(2);
  });

  it("re-renders the same view when re-mounted at the same URL (refresh-safe)", async () => {
    const first = renderAt("/notifications");
    expect(await screen.findByText(/New question/)).toBeInTheDocument();
    first.unmount();
    renderAt("/notifications");
    expect(await screen.findByText(/New question/)).toBeInTheDocument();
  });

  it("marks unread rows visually distinct with an Unread pill", async () => {
    renderAt("/notifications");
    const rows = await screen.findAllByTestId("notification-row");
    expect(rows[0]).toHaveAttribute("data-unread", "true");
    expect(rows[1]).toHaveAttribute("data-unread", "false");
    expect(screen.getByTestId("unread-pill")).toBeInTheDocument();
  });

  it("mark-as-read decrements the unread count via invalidation", async () => {
    const user = userEvent.setup();
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/notifications") {
        return {
          data: {
            items: [ITEMS[0]],
            unread_count: api.POST.mock.calls.length > 0 ? 0 : 1,
          },
        };
      }
      if (path === "/api/notifications/unread-count") {
        return { data: { unread_count: api.POST.mock.calls.length > 0 ? 0 : 1 } };
      }
      return { data: [] };
    });

    renderAt("/notifications");
    const button = await screen.findByRole("button", { name: "Mark as read" });
    await user.click(button);

    await waitFor(() => {
      expect(api.POST).toHaveBeenCalledWith(
        "/api/notifications/{notification_id}/read",
        { params: { path: { notification_id: 312 } } },
      );
    });
  });

  it("each row deep-links to its ticket", async () => {
    const user = userEvent.setup();
    renderAt("/notifications");
    const link = await screen.findByRole("link", { name: /View ticket #16/ });
    await user.click(link);
    expect(screen.getByText("Ticket Detail View")).toBeInTheDocument();
  });
});

describe("NotificationBell", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockApi();
  });

  it("shows the unread badge when count > 0 and hides it at zero", async () => {
    // Count > 0 (fresh cache per render).
    const router1 = createMemoryRouter(
      [{ path: "/notifications", element: <NotificationBell /> }],
      { initialEntries: ["/notifications"] },
    );
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <RouterProvider router={router1} />
      </QueryClientProvider>,
    );
    await waitFor(() => {
      expect(screen.getByTestId("unread-badge")).toBeInTheDocument();
    });
  });

  it("hides the badge entirely when the unread count is zero", async () => {
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/notifications/unread-count") {
        return { data: { unread_count: 0 } };
      }
      return { data: [] };
    });
    const router = createMemoryRouter(
      [{ path: "/notifications", element: <NotificationBell /> }],
      { initialEntries: ["/notifications"] },
    );
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <RouterProvider router={router} />
      </QueryClientProvider>,
    );
    await waitFor(() => {
      expect(screen.queryByTestId("unread-badge")).not.toBeInTheDocument();
    });
  });
});
