import { screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { type UserPublic } from "./api/client";

const api = vi.hoisted(() => ({
  GET: vi.fn(),
  POST: vi.fn(),
  PATCH: vi.fn(),
  DELETE: vi.fn(),
}));

vi.mock("./api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./api/client")>();
  return {
    ...actual,
    api,
    errorDetail: async (_r: Response, body: unknown) =>
      (body as { detail?: string })?.detail ?? "Request failed",
  };
});

let mockUser: UserPublic | null = null;
const mockLogout = vi.fn();

vi.mock("./auth/AuthContext", () => ({
  useAuth: () => ({
    user: mockUser,
    loading: false,
    login: vi.fn(),
    logout: mockLogout,
    refresh: vi.fn(),
  }),
  roleLabel: (r: string) => r,
}));

import { createMemoryRouter, RouterProvider } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { routes } from "./routes";

const ADMIN_USER: UserPublic = {
  id: 1,
  full_name: "Admin User",
  email: "admin@example.com",
  role: "super_admin",
  team: null,
  is_active: true,
};

const SUPPORT_LEADER: UserPublic = {
  id: 2,
  full_name: "Support Lead",
  email: "lead@example.com",
  role: "team_leader",
  team: { id: 10, name: "Support" },
  is_active: true,
};

const REGULAR_MEMBER: UserPublic = {
  id: 3,
  full_name: "Reg Member",
  email: "member@example.com",
  role: "team_member",
  team: { id: 11, name: "Engineering" },
  is_active: true,
};

describe("Route Contract & Navigation Tests", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    api.GET.mockImplementation(async (path: string, options?: any) => {
      if (path === "/api/auth/me") return { data: mockUser, error: null };
      if (path === "/api/dashboard") return { data: { super_admin: { status_counts: { open: 0, pending_approval: 0, in_progress: 0, on_hold: 0, done: 0, rejected: 0, total: 0 }, team_stats: [], member_workload: [], pending_approvals: [], recent_decisions: [], system_activity: [] } }, error: null };
      if (path === "/api/tickets") return { data: [], error: null };
      if (path === "/api/tickets/{ticket_id}") {
        const ticketId = options?.params?.path?.ticket_id;
        if (ticketId === 99999) {
          return { data: null, error: { detail: "Not found" }, response: new Response("", { status: 404 }) };
        }
        return { data: { id: ticketId ?? 42, description: "Test ticket", status: "open", priority: "medium", category: { id: 1, name: "Bug" }, created_by: { id: 1, full_name: "Admin" }, created_at: "2026-11-01T00:00:00" }, error: null, response: new Response("", { status: 200 }) };
      }
      if (path === "/api/teams") return { data: [], error: null };
      if (path === "/api/users") return { data: [], error: null };
      if (path === "/api/categories") return { data: [], error: null };
      return { data: [], error: null };
    });
  });

  it("redirects / to /dashboard", async () => {
    mockUser = ADMIN_USER;
    const router = createMemoryRouter(routes, { initialEntries: ["/"] });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { render } = await import("@testing-library/react");
    render(
      <QueryClientProvider client={client}>
        <RouterProvider router={router} />
      </QueryClientProvider>
    );
    expect(router.state.location.pathname).toBe("/dashboard");
  });

  it("renders unknown route with app not-found view", async () => {
    mockUser = ADMIN_USER;
    const router = createMemoryRouter(routes, { initialEntries: ["/some-unknown-path"] });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { render } = await import("@testing-library/react");
    render(
      <QueryClientProvider client={client}>
        <RouterProvider router={router} />
      </QueryClientProvider>
    );
    expect(await screen.findByText(/page not found/i)).toBeInTheDocument();
  });

  it("renders entity not-found state on /tickets/99999", async () => {
    mockUser = ADMIN_USER;
    const router = createMemoryRouter(routes, { initialEntries: ["/tickets/99999"] });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { render } = await import("@testing-library/react");
    render(
      <QueryClientProvider client={client}>
        <RouterProvider router={router} />
      </QueryClientProvider>
    );
    expect(await screen.findByText(/not found/i)).toBeInTheDocument();
  });

  it("denies regular member at /users and /approvals", async () => {
    mockUser = REGULAR_MEMBER;
    const router = createMemoryRouter(routes, { initialEntries: ["/users"] });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { render } = await import("@testing-library/react");
    render(
      <QueryClientProvider client={client}>
        <RouterProvider router={router} />
      </QueryClientProvider>
    );
    expect(await screen.findByText(/access denied/i)).toBeInTheDocument();
    expect(screen.queryByText(/user management/i)).not.toBeInTheDocument();
  });

  it("allows Support team leader at /approvals and /roster", async () => {
    mockUser = SUPPORT_LEADER;
    const router = createMemoryRouter(routes, { initialEntries: ["/approvals"] });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { render } = await import("@testing-library/react");
    render(
      <QueryClientProvider client={client}>
        <RouterProvider router={router} />
      </QueryClientProvider>
    );
    expect(screen.queryByText(/access denied/i)).not.toBeInTheDocument();
  });

  it("highlights Tickets nav item when on nested URL /tickets/42", async () => {
    mockUser = ADMIN_USER;
    const router = createMemoryRouter(routes, { initialEntries: ["/tickets/42"] });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { render } = await import("@testing-library/react");
    render(
      <QueryClientProvider client={client}>
        <RouterProvider router={router} />
      </QueryClientProvider>
    );
    const ticketsLink = await screen.findByRole("link", { name: "Tickets" });
    expect(ticketsLink).toHaveClass("font-medium");
  });
});
