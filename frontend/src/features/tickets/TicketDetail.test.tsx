import { screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  GET: vi.fn(),
  POST: vi.fn(),
}));

vi.mock("../../api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../../api/client")>();
  return {
    ...actual,
    api,
    errorDetail: async (_r: Response, body: unknown) =>
      (body as { detail?: string })?.detail ?? "Request failed",
  };
});

import TicketDetail from "./TicketDetail";
import { renderWithQuery } from "../../test-utils";
import type { UserPublic } from "../../api/client";

const ADMIN: UserPublic = {
  id: 1,
  full_name: "Admin",
  email: "admin@example.com",
  role: "super_admin",
  team: null,
  is_active: true,
};

const TEAM_MEMBER: UserPublic = {
  id: 7,
  full_name: "Riya Patel",
  email: "riya@example.com",
  role: "team_member",
  team: { id: 2, name: "Operations" },
  is_active: true,
};

const SUPPORT_LEADER: UserPublic = {
  id: 5,
  full_name: "Devendra Patel",
  email: "devendra@example.com",
  role: "team_leader",
  team: { id: 1, name: "Support" },
  is_active: true,
};

const TICKET = {
  id: 1,
  category: { id: 2, name: "Bug", needs_approval: false },
  description: "MySQL queries time out",
  priority: "high",
  status: "open",
  created_by: { id: 7, full_name: "Riya Patel", role: "team_member" },
  assigned_to: { id: 9, full_name: "Sam Osei", role: "team_member" },
  rejection_reason: null,
  created_at: "2026-10-31T10:15:00",
};

const AI_DETAIL = {
  model: "gpt-4.1-mini",
  recommended_member_id: 9,
  confidence: 0.87,
  reasoning: "Sam's profile lists MySQL and performance troubleshooting.",
  ranked_alternatives: [
    {
      member_id: 11,
      confidence: 0.41,
      reason: "General backend skills.",
    },
  ],
  inputs_summary: {
    category_name: "Bug",
    description_excerpt: "MySQL queries time out",
    profiles_provided: 4,
  },
};

const CREATED_ENTRY = {
  id: 1,
  event_type: "created",
  actor: { id: 7, full_name: "Riya Patel", role: "team_member" },
  from_status: null,
  to_status: "open",
  previous_assignee: null,
  new_assignee: null,
  reason: null,
  detail: null,
  created_at: "2026-10-31T10:15:00",
};

function mockHistory(entries: object[]) {
  api.GET.mockImplementation(async (path: string) => {
    if (path === "/api/tickets/{ticket_id}") return { data: TICKET };
    if (path === "/api/tickets/{ticket_id}/history")
      return { data: entries };
    return { data: [] };
  });
}

beforeEach(() => {
  vi.resetAllMocks();
});

describe("AI history entries", () => {
  it("renders the recommendation panel for ai_assigned with detail", async () => {
    mockHistory([
      CREATED_ENTRY,
      {
        id: 2,
        event_type: "ai_assigned",
        actor: null,
        from_status: null,
        to_status: null,
        previous_assignee: null,
        new_assignee: { id: 9, full_name: "Sam Osei", role: "team_member" },
        reason: null,
        detail: AI_DETAIL,
        created_at: "2026-10-31T10:16:00",
      },
    ]);
    renderWithQuery(<TicketDetail ticketId={1} user={ADMIN} onBack={() => {}} />);

    expect(await screen.findByText("Assigned by AI")).toBeInTheDocument();
    expect(screen.getByText(/gpt-4.1-mini/)).toBeInTheDocument();
    expect(screen.getByText(/87%/)).toBeInTheDocument();
    expect(
      screen.getByText(/Sam's profile lists MySQL/),
    ).toBeInTheDocument();
    // The ranked alternative is part of the panel too.
    expect(screen.getByText(/General backend skills\./)).toBeInTheDocument();
  });

  it("renders nothing AI-specific when detail is absent (unprivileged)", async () => {
    mockHistory([
      CREATED_ENTRY,
      {
        id: 2,
        event_type: "ai_assigned",
        actor: null,
        from_status: null,
        to_status: null,
        previous_assignee: null,
        new_assignee: { id: 9, full_name: "Sam Osei", role: "team_member" },
        reason: null,
        detail: null,
        created_at: "2026-10-31T10:16:00",
      },
    ]);
    renderWithQuery(
      <TicketDetail ticketId={1} user={TEAM_MEMBER} onBack={() => {}} />,
    );

    // The event itself is standard history; the payload never reaches the
    // client, so no panel renders.
    expect(await screen.findByText("Assigned by AI")).toBeInTheDocument();
    expect(screen.queryByText(/gpt-4.1-mini/)).not.toBeInTheDocument();
    expect(screen.queryByText(/87%/)).not.toBeInTheDocument();
  });

  it("renders a manual-assignment notice for ai_fallback with the reason", async () => {
    mockHistory([
      CREATED_ENTRY,
      {
        id: 2,
        event_type: "ai_fallback",
        actor: null,
        from_status: null,
        to_status: null,
        previous_assignee: null,
        new_assignee: null,
        reason: null,
        detail: { reason: "timeout", model: "gpt-4.1-mini" },
        created_at: "2026-10-31T10:16:00",
      },
    ]);
    renderWithQuery(<TicketDetail ticketId={1} user={ADMIN} onBack={() => {}} />);

    expect(
      await screen.findByText(/manual assignment available/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/timeout/)).toBeInTheDocument();
  });
});

describe("assignee dropdown team discovery", () => {
  const MEMBER_LIST = [
    { id: 9, full_name: "Sam Osei", role: "team_member" },
    { id: 2, full_name: "Root Admin", role: "super_admin" },
  ];

  it("a Support team leader discovers the team via /api/teams/led and never calls the admin-only /api/teams", async () => {
    const calls: string[] = [];
    api.GET.mockImplementation(async (path: string) => {
      calls.push(path);
      if (path === "/api/tickets/{ticket_id}") return { data: TICKET };
      if (path === "/api/tickets/{ticket_id}/history")
        return { data: [CREATED_ENTRY] };
      if (path === "/api/teams/led") return { data: [{ id: 1, name: "Support" }] };
      if (path === "/api/teams/{team_id}/members")
        return { data: MEMBER_LIST };
      return { data: [] };
    });
    renderWithQuery(
      <TicketDetail ticketId={1} user={SUPPORT_LEADER} onBack={() => {}} />,
    );

    // Regression: the leader previously hit GET /api/teams → 403 and the
    // assignee dropdown stayed empty.
    expect(
      await screen.findByRole("option", { name: "Sam Osei" }),
    ).toBeInTheDocument();
    expect(calls).toContain("/api/teams/led");
    expect(calls).not.toContain("/api/teams");
    // Super Admin accounts are never assignable.
    expect(
      screen.queryByRole("option", { name: "Root Admin" }),
    ).not.toBeInTheDocument();
  });

  it("a Super Admin still discovers the Support team via /api/teams", async () => {
    const calls: string[] = [];
    api.GET.mockImplementation(async (path: string) => {
      calls.push(path);
      if (path === "/api/tickets/{ticket_id}") return { data: TICKET };
      if (path === "/api/tickets/{ticket_id}/history")
        return { data: [CREATED_ENTRY] };
      if (path === "/api/teams") return { data: [{ id: 1, name: "Support" }] };
      if (path === "/api/teams/{team_id}/members")
        return { data: MEMBER_LIST };
      return { data: [] };
    });
    renderWithQuery(<TicketDetail ticketId={1} user={ADMIN} onBack={() => {}} />);

    expect(
      await screen.findByRole("option", { name: "Sam Osei" }),
    ).toBeInTheDocument();
    expect(calls).toContain("/api/teams");
    expect(calls).not.toContain("/api/teams/led");
  });
});
