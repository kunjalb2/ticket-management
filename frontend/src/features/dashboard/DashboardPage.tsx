import type { components } from "../../api/schema";
import { formatHours, formatCount, formatDate } from "../../lib/format";
import { useDashboard } from "./hooks";
import { useEscalationFlags } from "../escalation/hooks";
import { EscalationRiskSection } from "../escalation/EscalationRiskSection";
import { Card } from "../../components/ui/Card";
import { DonutChart } from "../../components/ui/charts/DonutChart";
import { BarChart } from "../../components/ui/charts/BarChart";
import { NeedsAttention, type AttentionItem } from "./NeedsAttention";
import {
  CircleDot,
  Clock,
  PlayCircle,
  PauseCircle,
  CheckCircle2,
  XCircle,
  Layers,
  AlertOctagon,
  AlertTriangle,
  MinusCircle,
  ArrowDown,
  type LucideIcon,
} from "lucide-react";

type StatusCounts = components["schemas"]["StatusCounts"];
type Ticket = components["schemas"]["TicketOut"];
type DecisionHistoryItem = components["schemas"]["DecisionHistoryItem"];
type PriorityBreakdown = components["schemas"]["PriorityBreakdown"];

interface StatusTileConfig {
  key: keyof StatusCounts;
  label: string;
  icon: LucideIcon;
  borderColor: string;
  bgColor: string;
  textColor: string;
}

const STATUS_TILE_CONFIGS: StatusTileConfig[] = [
  {
    key: "open",
    label: "open",
    icon: CircleDot,
    borderColor: "border-blue-300",
    bgColor: "bg-blue-50/60",
    textColor: "text-blue-700",
  },
  {
    key: "pending_approval",
    label: "pending approval",
    icon: Clock,
    borderColor: "border-purple-300",
    bgColor: "bg-purple-50/60",
    textColor: "text-purple-700",
  },
  {
    key: "in_progress",
    label: "in progress",
    icon: PlayCircle,
    borderColor: "border-indigo-300",
    bgColor: "bg-indigo-50/60",
    textColor: "text-indigo-700",
  },
  {
    key: "on_hold",
    label: "on hold",
    icon: PauseCircle,
    borderColor: "border-amber-300",
    bgColor: "bg-amber-50/60",
    textColor: "text-amber-700",
  },
  {
    key: "done",
    label: "done",
    icon: CheckCircle2,
    borderColor: "border-green-300",
    bgColor: "bg-green-50/60",
    textColor: "text-green-700",
  },
  {
    key: "rejected",
    label: "rejected",
    icon: XCircle,
    borderColor: "border-red-300",
    bgColor: "bg-red-50/60",
    textColor: "text-red-700",
  },
];

const PRIORITY_CONFIGS: {
  key: keyof PriorityBreakdown;
  label: string;
  icon: LucideIcon;
  borderColor: string;
  bgColor: string;
  textColor: string;
}[] = [
  {
    key: "critical",
    label: "critical",
    icon: AlertOctagon,
    borderColor: "border-red-300",
    bgColor: "bg-red-50/60",
    textColor: "text-red-700",
  },
  {
    key: "high",
    label: "high",
    icon: AlertTriangle,
    borderColor: "border-orange-300",
    bgColor: "bg-orange-50/60",
    textColor: "text-orange-700",
  },
  {
    key: "medium",
    label: "medium",
    icon: MinusCircle,
    borderColor: "border-amber-300",
    bgColor: "bg-amber-50/60",
    textColor: "text-amber-700",
  },
  {
    key: "low",
    label: "low",
    icon: ArrowDown,
    borderColor: "border-slate-300",
    bgColor: "bg-slate-50/60",
    textColor: "text-slate-700",
  },
];

function StatusTiles({
  counts,
  newLabel,
}: {
  counts: StatusCounts;
  newLabel?: boolean;
}) {
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-7">
      {STATUS_TILE_CONFIGS.map((cfg) => {
        const Icon = cfg.icon;
        const displayLabel = newLabel && cfg.key === "open" ? "new" : cfg.label;
        const count = counts[cfg.key];

        return (
          <div
            key={cfg.key}
            data-testid={`kpi-tile-${cfg.key}`}
            className={`rounded-lg border ${cfg.borderColor} ${cfg.bgColor} p-3 shadow-xs transition hover:shadow-sm`}
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium uppercase tracking-wider text-gray-500">
                {displayLabel}
              </span>
              <Icon className={`h-4 w-4 ${cfg.textColor}`} aria-hidden="true" />
            </div>
            <div className="mt-2 text-2xl font-bold text-gray-900">
              {formatCount(count)}
            </div>
            {/* Preserves text format for test compatibility */}
            <span className="sr-only">
              {displayLabel}: {formatCount(count)}
            </span>
          </div>
        );
      })}

      <div
        data-testid="kpi-tile-total"
        className="rounded-lg border border-blue-300 bg-blue-50 p-3 shadow-xs transition hover:shadow-sm"
      >
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold uppercase tracking-wider text-blue-800">
            total
          </span>
          <Layers className="h-4 w-4 text-blue-600" aria-hidden="true" />
        </div>
        <div className="mt-2 text-2xl font-bold text-blue-900">
          {formatCount(counts.total)}
        </div>
        <span className="sr-only">total: {formatCount(counts.total)}</span>
      </div>
    </div>
  );
}

function PriorityTiles({ breakdown }: { breakdown: PriorityBreakdown }) {
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      {PRIORITY_CONFIGS.map((p) => {
        const Icon = p.icon;
        const count = breakdown[p.key];
        return (
          <div
            key={p.key}
            data-testid={`kpi-priority-${p.key}`}
            className={`rounded-lg border ${p.borderColor} ${p.bgColor} p-3 shadow-xs`}
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium uppercase tracking-wider text-gray-500">
                {p.label}
              </span>
              <Icon className={`h-4 w-4 ${p.textColor}`} aria-hidden="true" />
            </div>
            <div className="mt-2 text-2xl font-bold text-gray-900">
              {formatCount(count)}
            </div>
            <span className="sr-only">
              {p.label}: {formatCount(count)}
            </span>
          </div>
        );
      })}
    </div>
  );
}

function PendingQueue({ queue }: { queue: Ticket[] }) {
  if (queue.length === 0) {
    return <p className="text-sm text-gray-500">No pending approvals</p>;
  }
  return (
    <ul className="divide-y divide-gray-100">
      {queue.map((t) => (
        <li key={t.id} className="flex items-center gap-3 py-2 text-sm">
          <span className="text-xs font-mono text-gray-400">#{t.id}</span>
          <span className="truncate font-medium text-gray-800">{t.description}</span>
          <span className="ml-auto text-xs text-gray-500">
            {t.created_by.full_name}
          </span>
        </li>
      ))}
    </ul>
  );
}

function DecisionHistory({ history }: { history: DecisionHistoryItem[] }) {
  if (history.length === 0) {
    return <p className="text-sm text-gray-500">No decisions yet</p>;
  }
  return (
    <table className="w-full text-sm">
      <thead>
        <tr className="border-b border-gray-100 text-left text-xs font-semibold uppercase text-gray-500">
          <th className="py-2">Ticket</th>
          <th className="py-2">Decision</th>
          <th className="py-2">Reason</th>
          <th className="py-2">Decided at</th>
        </tr>
      </thead>
      <tbody className="divide-y divide-gray-100">
        {history.map((h) => (
          <tr key={`${h.ticket_id}-${h.decided_at}`}>
            <td className="py-2 font-mono text-xs">#{h.ticket_id}</td>
            <td className="py-2">
              <span
                className={`inline-flex rounded-full px-2 py-0.5 text-xs font-semibold ${
                  h.decision === "approved"
                    ? "bg-green-100 text-green-800"
                    : "bg-red-100 text-red-800"
                }`}
              >
                {h.decision}
              </span>
            </td>
            <td className="py-2 text-gray-600">{h.reason ?? "—"}</td>
            <td className="py-2 text-xs text-gray-500">
              {formatDate(h.decided_at)}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/**
 * Role-driven dashboard view (feature 005 + 006):
 * Renders role-specific sections with KPI tiles, charts, Needs Attention, and responsive layout.
 */
export default function DashboardPage() {
  const dashboard = useDashboard();
  // Feature 016 (research D13): separate query — a slow AI enrichment can
  // never delay the dashboard payload (SC-001). Disabled for members, so
  // their dashboard is byte-identical (SC-005).
  const escalationFlags = useEscalationFlags();

  if (dashboard.isLoading) {
    return (
      <div className="flex h-48 items-center justify-center">
        <p className="text-sm text-gray-500">Loading…</p>
      </div>
    );
  }
  if (dashboard.isError || !dashboard.data) {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
        Failed to load dashboard
      </div>
    );
  }
  const data = dashboard.data;

  // Build Needs Attention items per role. Feature 016 (FR-002): one
  // "At-risk tickets" item for leader/admin, count = active flags; while
  // the flags query is loading/degraded the count is simply 0 (hidden).
  const activeFlags = escalationFlags.data?.summary.active ?? 0;
  const superAdminAttention: AttentionItem[] = data.super_admin
    ? [
        {
          id: "pending_approvals",
          label: "Pending approvals",
          count: data.super_admin.pending_approvals,
          href: "/approvals",
          description: "Tickets requiring administrative or leader authorization",
        },
        {
          id: "at_risk_tickets",
          label: "At-risk tickets",
          count: activeFlags,
          description: "Tickets flagged as escalation risks in your scope",
        },
      ]
    : [];

  const teamLeaderAttention: AttentionItem[] = data.team_leader
    ? [
        {
          id: "leader_queue",
          label: "Approvals awaiting decision",
          count: data.team_leader.pending_queue.length,
          href: "/approvals",
          description: "Tickets submitted by your team members awaiting decision",
        },
        {
          id: "at_risk_tickets",
          label: "At-risk tickets",
          count: activeFlags,
          description: "Tickets flagged as escalation risks in your scope",
        },
      ]
    : [];

  const supportMemberAttention: AttentionItem[] = data.support_member
    ? [
        {
          id: "critical_open",
          label: "Critical open tickets",
          count: data.support_member.assigned_by_priority.critical,
          href: "/tickets",
          description: "Urgent items assigned to you that are open or in progress",
        },
      ]
    : [];

  const teamMemberAttention: AttentionItem[] = data.team_member
    ? [
        {
          id: "awaiting_response",
          label: "Awaiting response",
          count: data.team_member.awaiting_response_count,
          href: "/tickets",
          description: "Your tickets waiting for feedback or next steps",
        },
      ]
    : [];

  return (
    <div className="mx-auto max-w-6xl space-y-8">
      {/* Super Admin Section */}
      {data.super_admin && (
        <section className="space-y-6" aria-label="Organization overview">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-bold text-gray-900">
              Organization overview
            </h2>
          </div>

          <NeedsAttention items={superAdminAttention} />

          {/* Feature 016: escalation-risk section (leader/admin only). */}
          <EscalationRiskSection />

          <StatusTiles counts={data.super_admin.status_counts} />

          {/* Pending approvals figure banner (keeps compatibility) */}
          <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm shadow-xs">
            <span className="font-semibold text-amber-900">
              Pending approvals: {formatCount(data.super_admin.pending_approvals)}
            </span>
          </div>

          {/* Charts Row */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card elev="raised" title="Status Breakdown">
              <DonutChart
                title="Status Breakdown"
                data={[
                  { label: "Open", value: data.super_admin.status_counts.open, color: "#2563eb" },
                  { label: "Pending Approval", value: data.super_admin.status_counts.pending_approval, color: "#7c3aed" },
                  { label: "In Progress", value: data.super_admin.status_counts.in_progress, color: "#4f46e5" },
                  { label: "On Hold", value: data.super_admin.status_counts.on_hold, color: "#d97706" },
                  { label: "Done", value: data.super_admin.status_counts.done, color: "#16a34a" },
                  { label: "Rejected", value: data.super_admin.status_counts.rejected, color: "#dc2626" },
                ]}
              />
            </Card>

            <Card elev="raised" title="Team Distribution">
              <BarChart
                title="Team Distribution"
                data={data.super_admin.team_stats.map((row) => ({
                  label: row.team.name,
                  value: row.status_counts.total,
                }))}
              />
            </Card>
          </div>

          {/* Team stats table */}
          <Card elev="raised" title="Team stats">
            {data.super_admin.team_stats.length === 0 ? (
              <p className="text-sm text-gray-500">No teams yet</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-gray-100 text-left text-xs font-semibold uppercase text-gray-500">
                      <th className="py-2">Team</th>
                      <th className="py-2">Total</th>
                      <th className="py-2">Open</th>
                      <th className="py-2">Pending approval</th>
                      <th className="py-2">In progress</th>
                      <th className="py-2">On hold</th>
                      <th className="py-2">Done</th>
                      <th className="py-2">Rejected</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-100">
                    {data.super_admin.team_stats.map((row) => (
                      <tr key={row.team.id} className="hover:bg-gray-50/50">
                        <td className="py-2 font-medium text-gray-900">
                          {row.team.name}
                        </td>
                        <td className="py-2 font-semibold">
                          {formatCount(row.status_counts.total)}
                        </td>
                        <td className="py-2">{formatCount(row.status_counts.open)}</td>
                        <td className="py-2">
                          {formatCount(row.status_counts.pending_approval)}
                        </td>
                        <td className="py-2">
                          {formatCount(row.status_counts.in_progress)}
                        </td>
                        <td className="py-2">
                          {formatCount(row.status_counts.on_hold)}
                        </td>
                        <td className="py-2">{formatCount(row.status_counts.done)}</td>
                        <td className="py-2">
                          {formatCount(row.status_counts.rejected)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          {/* Workload table */}
          <Card elev="raised" title="Support member workload">
            {data.super_admin.member_workload.length === 0 ? (
              <p className="text-sm text-gray-500">No Support members yet</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-gray-100 text-left text-xs font-semibold uppercase text-gray-500">
                      <th className="py-2">Member</th>
                      <th className="py-2">Assigned open</th>
                      <th className="py-2">Completed</th>
                      <th className="py-2">Avg completion (hours)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-100">
                    {data.super_admin.member_workload.map((row) => (
                      <tr key={row.member.id} className="hover:bg-gray-50/50">
                        <td className="py-2 font-medium text-gray-900">
                          {row.member.full_name}
                        </td>
                        <td className="py-2">{formatCount(row.assigned_open)}</td>
                        <td className="py-2">{formatCount(row.completed)}</td>
                        <td className="py-2">
                          {formatHours(row.avg_completion_hours)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </section>
      )}

      {/* Team Leader Section */}
      {data.team_leader && (
        <section className="space-y-6" aria-label="Team overview">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-bold text-gray-900">My teams</h2>
          </div>

          <NeedsAttention items={teamLeaderAttention} />

          {/* Feature 016: escalation-risk section (leader/admin only). */}
          <EscalationRiskSection />

          <StatusTiles counts={data.team_leader.team_status_overview} />

          <div className="rounded-lg border border-blue-200 bg-blue-50 p-4 text-sm shadow-xs">
            <span className="font-semibold text-blue-900">
              Raised tickets: {formatCount(data.team_leader.raised_count)}
            </span>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card elev="raised" title="Status Breakdown">
              <DonutChart
                title="Status Breakdown"
                data={[
                  { label: "Open", value: data.team_leader.team_status_overview.open, color: "#2563eb" },
                  { label: "Pending Approval", value: data.team_leader.team_status_overview.pending_approval, color: "#7c3aed" },
                  { label: "In Progress", value: data.team_leader.team_status_overview.in_progress, color: "#4f46e5" },
                  { label: "On Hold", value: data.team_leader.team_status_overview.on_hold, color: "#d97706" },
                  { label: "Done", value: data.team_leader.team_status_overview.done, color: "#16a34a" },
                  { label: "Rejected", value: data.team_leader.team_status_overview.rejected, color: "#dc2626" },
                ]}
              />
            </Card>

            <Card elev="raised" title="Pending approvals">
              <PendingQueue queue={data.team_leader.pending_queue} />
            </Card>
          </div>

          <Card elev="raised" title="My decisions">
            <DecisionHistory history={data.team_leader.decision_history} />
          </Card>
        </section>
      )}

      {/* Support Member Section */}
      {data.support_member && (
        <section className="space-y-6" aria-label="My work">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-bold text-gray-900">My work</h2>
          </div>

          <NeedsAttention items={supportMemberAttention} />

          <Card elev="raised" title="Assigned by status">
            <StatusTiles
              counts={data.support_member.assigned_by_status}
              newLabel
            />
          </Card>

          <Card elev="raised" title="By priority">
            <PriorityTiles
              breakdown={data.support_member.assigned_by_priority}
            />
          </Card>
        </section>
      )}

      {/* Team Member Section */}
      {data.team_member && (
        <section className="space-y-6" aria-label="My tickets">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-bold text-gray-900">My tickets</h2>
          </div>

          <NeedsAttention items={teamMemberAttention} />

          <StatusTiles counts={data.team_member.status_counts} />

          <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm shadow-xs">
            <span className="font-semibold text-amber-900">
              Awaiting response: {formatCount(data.team_member.awaiting_response_count)}
            </span>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card elev="raised" title="Raised by me">
              {data.team_member.my_tickets.length === 0 ? (
                <p className="text-sm text-gray-500">No tickets yet</p>
              ) : (
                <ul className="divide-y divide-gray-100">
                  {data.team_member.my_tickets.map((t) => (
                    <li key={t.id} className="flex items-center gap-3 py-2 text-sm">
                      <span className="font-mono text-xs text-gray-400">#{t.id}</span>
                      <span className="truncate font-medium text-gray-800">
                        {t.description}
                      </span>
                      <span className="ml-auto text-xs text-gray-500">
                        {t.status.replace("_", " ")}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <Card elev="raised" title="Recent activity">
              {data.team_member.recent_activity.length === 0 ? (
                <p className="text-sm text-gray-500">No recent activity</p>
              ) : (
                <ul className="divide-y divide-gray-100">
                  {data.team_member.recent_activity.map((e, i) => (
                    <li
                      key={`${e.ticket_id}-${e.created_at}-${i}`}
                      data-testid="activity-item"
                      className="flex items-center gap-3 py-2 text-sm"
                    >
                      <span className="font-mono text-xs text-gray-400">
                        #{e.ticket_id}
                      </span>
                      <span className="font-medium text-gray-700">
                        {e.event_type}
                      </span>
                      <span className="ml-auto text-xs text-gray-500">
                        {e.actor ? e.actor.full_name : "system"} · {formatDate(e.created_at)}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
        </section>
      )}
    </div>
  );
}
