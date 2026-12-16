import { screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  GET: vi.fn(),
}));

vi.mock("../../api/client", () => ({
  api,
  errorDetail: async (_r: Response, body: unknown) =>
    (body as { detail?: string })?.detail ?? "Request failed",
}));

import DashboardPage from "./DashboardPage";
import { renderWithQuery } from "../../test-utils";

const COUNTS = {
  open: 8,
  pending_approval: 3,
  in_progress: 12,
  on_hold: 5,
  done: 10,
  rejected: 4,
  total: 42,
};

const SUPER_ADMIN = {
  super_admin: {
    status_counts: COUNTS,
    pending_approvals: 3,
    team_stats: [
      { team: { id: 1, name: "Support" }, status_counts: COUNTS },
      {
        team: { id: 2, name: "Quiet Team" },
        status_counts: { ...COUNTS, total: 0, open: 0 },
      },
    ],
    member_workload: [
      {
        member: { id: 9, full_name: "Sam Osei", role: "team_member" },
        assigned_open: 4,
        completed: 11,
        avg_completion_hours: 26.5,
      },
      {
        member: { id: 10, full_name: "Ana Nowak", role: "team_member" },
        assigned_open: 0,
        completed: 0,
        avg_completion_hours: null,
      },
    ],
  },
  team_leader: null,
  team_member: null,
  support_member: null,
};

// Feature 016: the dashboard page also fetches escalation flags (leader/
  // admin) — route the mock by path so the flags query gets a typed payload.
  const EMPTY_FLAGS = {
    flags: [],
    summary: { active: 0, applied: 0, dismissed: 0 },
    evaluation: { layer: "ai_enriched" },
  };
  function mockDashboard(payload: unknown) {
    api.GET.mockImplementation(async (path: string) => {
      if (path !== "/api/dashboard") return { data: EMPTY_FLAGS };
      // Error-style payloads ({ error, response }) pass through verbatim.
      if (
        typeof payload === "object" &&
        payload !== null &&
        "error" in payload
      ) {
        return payload as { error: unknown };
      }
      return { data: payload };
    });
  }

  beforeEach(() => {
    vi.resetAllMocks();
  });

describe("DashboardPage — super_admin section", () => {
  it("renders per-status tiles and the total", async () => {
    mockDashboard(SUPER_ADMIN);
    renderWithQuery(<DashboardPage />);
    expect(await screen.findByText("open: 8")).toBeInTheDocument();
    expect(screen.getByText("pending approval: 3")).toBeInTheDocument();
    expect(screen.getByText("in progress: 12")).toBeInTheDocument();
    expect(screen.getByText("on hold: 5")).toBeInTheDocument();
    expect(screen.getByText("done: 10")).toBeInTheDocument();
    expect(screen.getByText("rejected: 4")).toBeInTheDocument();
    expect(screen.getByText("total: 42")).toBeInTheDocument();
  });

  it("renders the pending-approvals figure", async () => {
    mockDashboard(SUPER_ADMIN);
    renderWithQuery(<DashboardPage />);
    expect(await screen.findByText("Pending approvals: 3")).toBeInTheDocument();
  });

  it("renders one team-stats row per team, including a zero-ticket team", async () => {
    mockDashboard(SUPER_ADMIN);
    renderWithQuery(<DashboardPage />);
    const support = await screen.findByRole("row", { name: /Support/ });
    expect(support).toHaveTextContent("42");
    const quiet = screen.getByRole("row", { name: /Quiet Team/ });
    expect(quiet).toHaveTextContent("0");
  });

  it("renders member workload rows, including a null avg completion", async () => {
    mockDashboard(SUPER_ADMIN);
    renderWithQuery(<DashboardPage />);
    const sam = await screen.findByRole("row", { name: /Sam Osei/ });
    expect(sam).toHaveTextContent("4");
    expect(sam).toHaveTextContent("11");
    expect(sam).toHaveTextContent("26.5");
    const ana = screen.getByRole("row", { name: /Ana Nowak/ });
    expect(ana).toHaveTextContent("0");
    // Zero completed tickets → no fabricated average.
    expect(ana).toHaveTextContent("—");
  });

  it("formats fractional avg_completion_hours to <= 2 decimals and tiny numbers to 0", async () => {
    const fractionalPayload = {
      ...SUPER_ADMIN,
      super_admin: {
        ...SUPER_ADMIN.super_admin,
        member_workload: [
          {
            member: { id: 11, full_name: "Fractional User", role: "team_member" },
            assigned_open: 1,
            completed: 2,
            avg_completion_hours: 1.56789,
          },
          {
            member: { id: 12, full_name: "Tiny User", role: "team_member" },
            assigned_open: 1,
            completed: 2,
            avg_completion_hours: 0.00148148,
          },
        ],
      },
    };
    mockDashboard(fractionalPayload);
    renderWithQuery(<DashboardPage />);
    const frac = await screen.findByRole("row", { name: /Fractional User/ });
    expect(frac).toHaveTextContent("1.57");
    expect(frac).not.toHaveTextContent("1.56789");

    const tiny = screen.getByRole("row", { name: /Tiny User/ });
    expect(tiny).toHaveTextContent("0");
    expect(tiny).not.toHaveTextContent("0.00148148");
  });

  it("renders explicit zero states for an empty org (SC-006)", async () => {
    mockDashboard({
        super_admin: {
          status_counts: {
            open: 0,
            pending_approval: 0,
            in_progress: 0,
            on_hold: 0,
            done: 0,
            rejected: 0,
            total: 0,
          },
          pending_approvals: 0,
          team_stats: [],
          member_workload: [],
        },
        team_leader: null,
        team_member: null,
        support_member: null,
    });
    renderWithQuery(<DashboardPage />);
    expect(await screen.findByText("total: 0")).toBeInTheDocument();
    expect(screen.getByText("Pending approvals: 0")).toBeInTheDocument();
    expect(screen.getByText("No teams yet")).toBeInTheDocument();
    expect(screen.getByText("No Support members yet")).toBeInTheDocument();
  });

  it("renders an error state when the dashboard fails to load", async () => {
    mockDashboard({
      error: { detail: "Not authenticated" },
      response: { status: 401 },
    });
    renderWithQuery(<DashboardPage />);
    expect(
      await screen.findByText("Failed to load dashboard"),
    ).toBeInTheDocument();
  });
});

// --- team_leader section (US2) ------------------------------------------------

const TICKET_BASE = {
  category: { id: 2, name: "Infra Issue", needs_approval: true },
  priority: "high",
  rejection_reason: null,
  created_at: "2026-10-30T10:15:00",
  updated_at: "2026-10-30T10:15:00",
  assigned_to: null,
};

const TEAM_LEADER = {
  super_admin: null,
  team_leader: {
    team_status_overview: {
      open: 2,
      pending_approval: 2,
      in_progress: 1,
      on_hold: 0,
      done: 0,
      rejected: 0,
      total: 5,
    },
    raised_count: 5,
    pending_queue: [
      {
        ...TICKET_BASE,
        id: 7,
        description: "Printer offline again",
        status: "pending_approval",
        created_by: { id: 5, full_name: "Riya Patel", role: "team_member" },
      },
      {
        ...TICKET_BASE,
        id: 6,
        description: "VPN drops hourly",
        status: "pending_approval",
        created_by: { id: 5, full_name: "Riya Patel", role: "team_member" },
      },
    ],
    decision_history: [
      {
        ticket_id: 4,
        decision: "rejected",
        reason: "duplicate request",
        decided_at: "2026-10-30T09:41:00",
      },
      {
        ticket_id: 3,
        decision: "approved",
        reason: null,
        decided_at: "2026-10-30T08:10:00",
      },
    ],
  },
  team_member: null,
  support_member: null,
};

describe("DashboardPage — team_leader section", () => {
  it("renders the team status overview and raised count", async () => {
    mockDashboard(TEAM_LEADER);
    renderWithQuery(<DashboardPage />);
    expect(await screen.findByText("open: 2")).toBeInTheDocument();
    expect(screen.getByText("pending approval: 2")).toBeInTheDocument();
    expect(screen.getByText("Raised tickets: 5")).toBeInTheDocument();
  });

  it("lists the pending-approval queue", async () => {
    mockDashboard(TEAM_LEADER);
    renderWithQuery(<DashboardPage />);
    expect(
      await screen.findByText("Printer offline again"),
    ).toBeInTheDocument();
    expect(screen.getByText("VPN drops hourly")).toBeInTheDocument();
  });

  it("lists the decision history", async () => {
    mockDashboard(TEAM_LEADER);
    renderWithQuery(<DashboardPage />);
    const rejected = await screen.findByRole("row", { name: /rejected/ });
    expect(rejected).toHaveTextContent("#4");
    expect(rejected).toHaveTextContent("duplicate request");
    const approved = screen.getByRole("row", { name: /approved/ });
    expect(approved).toHaveTextContent("#3");
  });

  it("renders empty states for an empty queue and history (SC-006)", async () => {
    mockDashboard({
        super_admin: null,
        team_leader: {
          team_status_overview: {
            open: 0,
            pending_approval: 0,
            in_progress: 0,
            on_hold: 0,
            done: 0,
            rejected: 0,
            total: 0,
          },
          raised_count: 0,
          pending_queue: [],
          decision_history: [],
        },
        team_member: null,
        support_member: null,
      });
    renderWithQuery(<DashboardPage />);
    expect(
      await screen.findByText("No pending approvals"),
    ).toBeInTheDocument();
    expect(screen.getByText("No decisions yet")).toBeInTheDocument();
  });
});

// --- support_member section (US3) ----------------------------------------------

const SUPPORT_MEMBER = {
  super_admin: null,
  team_leader: null,
  team_member: null,
  support_member: {
    assigned_by_status: {
      open: 2,
      pending_approval: 0,
      in_progress: 3,
      on_hold: 1,
      done: 0,
      rejected: 0,
      total: 6,
    },
    assigned_by_priority: { low: 1, medium: 2, high: 3, critical: 0 },
  },
};

describe("DashboardPage — support_member section", () => {
  it("renders assigned-by-status groups", async () => {
    mockDashboard(SUPPORT_MEMBER);
    renderWithQuery(<DashboardPage />);
    expect(await screen.findByText("new: 2")).toBeInTheDocument();
    expect(screen.getByText("in progress: 3")).toBeInTheDocument();
    expect(screen.getByText("on hold: 1")).toBeInTheDocument();
    expect(screen.getByText("done: 0")).toBeInTheDocument();
    expect(screen.getByText("total: 6")).toBeInTheDocument();
  });

  it("renders the priority breakdown, including a zero priority", async () => {
    mockDashboard(SUPPORT_MEMBER);
    renderWithQuery(<DashboardPage />);
    expect(await screen.findByText("low: 1")).toBeInTheDocument();
    expect(screen.getByText("medium: 2")).toBeInTheDocument();
    expect(screen.getByText("high: 3")).toBeInTheDocument();
    expect(screen.getByText("critical: 0")).toBeInTheDocument();
  });

  it("renders explicit zero states for a member with zero assignments", async () => {
    mockDashboard({
        super_admin: null,
        team_leader: null,
        team_member: null,
        support_member: {
          assigned_by_status: {
            open: 0,
            pending_approval: 0,
            in_progress: 0,
            on_hold: 0,
            done: 0,
            rejected: 0,
            total: 0,
          },
          assigned_by_priority: { low: 0, medium: 0, high: 0, critical: 0 },
        },
      });
    renderWithQuery(<DashboardPage />);
    expect(await screen.findByText("new: 0")).toBeInTheDocument();
    expect(screen.getByText("total: 0")).toBeInTheDocument();
    expect(screen.getByText("critical: 0")).toBeInTheDocument();
  });
});

// --- team_member section (US4) --------------------------------------------------

const TEAM_MEMBER = {
  super_admin: null,
  team_leader: null,
  team_member: {
    my_tickets: [
      {
        ...TICKET_BASE,
        id: 11,
        description: "My broken printer",
        priority: "medium",
        status: "open",
        created_by: { id: 5, full_name: "Riya Patel", role: "team_member" },
      },
      {
        ...TICKET_BASE,
        id: 10,
        description: "My older request",
        priority: "low",
        status: "in_progress",
        created_by: { id: 5, full_name: "Riya Patel", role: "team_member" },
      },
    ],
    status_counts: {
      open: 1,
      pending_approval: 0,
      in_progress: 1,
      on_hold: 0,
      done: 0,
      rejected: 0,
      total: 2,
    },
    awaiting_response_count: 1,
    recent_activity: [
      {
        ticket_id: 11,
        event_type: "assigned",
        actor: { id: 9, full_name: "Sam Osei", role: "team_member" },
        from_status: null,
        to_status: null,
        created_at: "2026-10-30T11:02:00",
      },
      {
        ticket_id: 11,
        event_type: "created",
        actor: { id: 5, full_name: "Riya Patel", role: "team_member" },
        from_status: null,
        to_status: "open",
        created_at: "2026-10-30T10:15:00",
      },
    ],
  },
  support_member: null,
};

describe("DashboardPage — team_member section", () => {
  it("renders raised tickets with their statuses and awaiting-response count", async () => {
    mockDashboard(TEAM_MEMBER);
    renderWithQuery(<DashboardPage />);
    expect(await screen.findByText("My broken printer")).toBeInTheDocument();
    expect(screen.getByText("My older request")).toBeInTheDocument();
    expect(screen.getByText("Awaiting response: 1")).toBeInTheDocument();
  });

  it("renders the newest-first activity feed", async () => {
    mockDashboard(TEAM_MEMBER);
    renderWithQuery(<DashboardPage />);
    const items = await screen.findAllByTestId("activity-item");
    expect(items).toHaveLength(2);
    expect(items[0]).toHaveTextContent("assigned");
    expect(items[1]).toHaveTextContent("created");
  });

  it("renders empty states with no tickets and no activity (SC-006)", async () => {
    mockDashboard({
        super_admin: null,
        team_leader: null,
        team_member: {
          my_tickets: [],
          status_counts: {
            open: 0,
            pending_approval: 0,
            in_progress: 0,
            on_hold: 0,
            done: 0,
            rejected: 0,
            total: 0,
          },
          awaiting_response_count: 0,
          recent_activity: [],
        },
        support_member: null,
      });
    renderWithQuery(<DashboardPage />);
    expect(await screen.findByText("No tickets yet")).toBeInTheDocument();
    expect(screen.getByText("No recent activity")).toBeInTheDocument();
  });
});

describe("DashboardPage — User Story 4 enhancements", () => {
  it("renders a Needs Attention section at the top for Super Admin pending approvals", async () => {
    mockDashboard(SUPER_ADMIN);
    renderWithQuery(<DashboardPage />);
    const attention = await screen.findByRole("region", { name: /needs attention/i });
    expect(attention).toBeInTheDocument();
    expect(attention).toHaveTextContent(/pending approvals/i);
    expect(attention).toHaveTextContent("3");
  });

  it("renders DonutChart and BarChart for Super Admin org data", async () => {
    mockDashboard(SUPER_ADMIN);
    renderWithQuery(<DashboardPage />);
    expect(await screen.findByRole("img", { name: /status breakdown/i })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /team distribution/i })).toBeInTheDocument();
  });

  it("renders Needs Attention for Team Leader pending queue", async () => {
    mockDashboard(TEAM_LEADER);
    renderWithQuery(<DashboardPage />);
    const attention = await screen.findByRole("region", { name: /needs attention/i });
    expect(attention).toBeInTheDocument();
    expect(attention).toHaveTextContent(/approvals awaiting decision/i);
  });

  it("renders Needs Attention for Support Member critical open tickets", async () => {
    const supportWithCritical = {
      ...SUPPORT_MEMBER,
      support_member: {
        ...SUPPORT_MEMBER.support_member,
        assigned_by_priority: { low: 1, medium: 2, high: 3, critical: 2 },
      },
    };
    mockDashboard(supportWithCritical);
    renderWithQuery(<DashboardPage />);
    const attention = await screen.findByRole("region", { name: /needs attention/i });
    expect(attention).toBeInTheDocument();
    expect(attention).toHaveTextContent(/critical open tickets/i);
    expect(attention).toHaveTextContent("2");
  });

  it("renders Needs Attention for Member awaiting response tickets", async () => {
    mockDashboard(TEAM_MEMBER);
    renderWithQuery(<DashboardPage />);
    const attention = await screen.findByRole("region", { name: /needs attention/i });
    expect(attention).toBeInTheDocument();
    expect(attention).toHaveTextContent(/awaiting response/i);
    expect(attention).toHaveTextContent("1");
  });

  it("ensures KPI total figure matches the team stats total cell (FR-019)", async () => {
    mockDashboard(SUPER_ADMIN);
    renderWithQuery(<DashboardPage />);
    const totalTile = await screen.findByTestId("kpi-tile-total");
    expect(totalTile).toHaveTextContent("42");
    // Team stats row for Support has 42 total
    const supportRow = screen.getByRole("row", { name: /Support/ });
    expect(supportRow).toHaveTextContent("42");
  });

  it("uses responsive grid classes that reflow to single column on small screens (FR-020)", async () => {
    mockDashboard(SUPER_ADMIN);
    const { container } = renderWithQuery(<DashboardPage />);
    await screen.findByRole("region", { name: /needs attention/i });
    const grid = container.querySelector(".grid-cols-1");
    expect(grid).toBeInTheDocument();
  });
});
