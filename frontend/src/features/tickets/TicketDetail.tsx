import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  api,
  type HistoryEventType,
  type TicketStatus,
  type UserPublic,
} from "../../api/client";
import {
  useAssignTicket,
  useChangeStatus,
  useDecideTicket,
  useTicket,
  useTicketHistory,
} from "./hooks";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Modal } from "../../components/ui/Modal";
import { useToast } from "../../components/ui/Toast";
import { formatPercent } from "../../lib/format";
import { CommentThread } from "./CommentThread";
import { findSupportTeam } from "./supportTeam";

/** Client-side mirror of FR-018 — convenience only; the server re-validates
 * every transition and its refusals are surfaced verbatim. */
const LEGAL_NEXT: Record<TicketStatus, TicketStatus[]> = {
  pending_approval: ["open", "rejected"],
  open: ["in_progress"],
  in_progress: ["on_hold", "done"],
  on_hold: ["in_progress", "done"],
  done: [],
  rejected: [],
};

const EVENT_LABEL: Record<HistoryEventType, string> = {
  created: "created",
  approved: "approved",
  rejected: "rejected",
  assigned: "assigned",
  reassigned: "reassigned",
  status_changed: "status changed",
  commented: "commented",
  ai_assigned: "Assigned by AI",
  ai_fallback: "AI assignment failed",
  // Feature 016 — governed priority escalation (human actor).
  priority_changed: "priority changed",
};

const userName = (u: { full_name: string } | null | undefined) =>
  u ? u.full_name : "—";

interface SupportMember {
  id: number;
  full_name: string;
}

function useSupportMembers(enabled: boolean, role: UserPublic["role"] | undefined) {
  return useQuery({
    queryKey: ["tickets", "support-members"],
    queryFn: async (): Promise<SupportMember[]> => {
      // GET /api/teams is Super Admin-only; leaders discover the Support team
      // through /api/teams/led (see supportTeam.ts).
      const support = await findSupportTeam(role);
      if (!support) return [];
      const members = await api.GET("/api/teams/{team_id}/members", {
        params: { path: { team_id: support.id } },
      });
      if (members.error) throw new Error("Failed to load Support members");
      return (members.data ?? []).filter((m) => m.role !== "super_admin");
    },
    enabled,
  });
}

export default function TicketDetail({
  ticketId,
  user,
  onBack,
}: {
  ticketId: number;
  user: UserPublic;
  onBack: () => void;
}) {
  const ticket = useTicket(ticketId);
  const history = useTicketHistory(ticketId);
  const decide = useDecideTicket();
  const assign = useAssignTicket();
  const changeStatus = useChangeStatus();
  const { show } = useToast();

  const [actionError, setActionError] = useState<string | null>(null);
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState("");
  const [assigneeId, setAssigneeId] = useState("");

  const isAdmin = user?.role === "super_admin";
  const isLeader = user?.role === "team_leader";
  const isSupportLeader =
    isLeader &&
    user?.team?.name.toLowerCase() === "support";
  const canAssign = isAdmin || isSupportLeader;
  const members = useSupportMembers(canAssign, user?.role);

  // Status buttons are for the assigned member, a team leader, or a super admin
  const canChangeStatus =
    ticket.data != null &&
    (isAdmin || isLeader || (user != null && ticket.data.assigned_to?.id === user.id));
  const nextStatuses = ticket.data ? LEGAL_NEXT[ticket.data.status] : [];

  function runAction(fn: () => Promise<void>, successMessage?: string) {
    setActionError(null);
    fn()
      .then(() => {
        if (successMessage) {
          show({ kind: "success", message: successMessage });
        }
      })
      .catch((err: Error) => {
        setActionError(err.message);
        show({ kind: "error", message: err.message });
      });
  }

  if (ticket.isLoading) {
    return <p className="p-6 text-sm text-gray-500">Loading…</p>;
  }
  if (ticket.isError || !ticket.data) {
    return (
      <div className="mx-auto max-w-3xl p-6">
        <p className="text-sm text-red-600">{(ticket.error as Error)?.message}</p>
        <button onClick={onBack} className="mt-3 text-sm text-blue-600 underline">
          Back to tickets
        </button>
      </div>
    );
  }

  const t = ticket.data;

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <Button variant="secondary" size="sm" onClick={onBack}>
        ← Back to tickets
      </Button>

      <section className="rounded-lg border border-gray-200 bg-white p-6 shadow-xs">
        <div className="flex items-center justify-between">
          <h2 className="font-semibold text-gray-900">
            #{t.id} · {t.category.name}
          </h2>
          <Badge kind="status" value={t.status} />
        </div>
        <p className="mt-3 whitespace-pre-wrap text-sm text-gray-800">{t.description}</p>
        {t.awaiting_response && (
          <p
            className="mt-3 inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-700"
            data-testid="awaiting-response"
          >
            Awaiting response
          </p>
        )}
        <dl className="mt-4 grid grid-cols-2 gap-3 text-sm text-gray-600 md:grid-cols-4">
          <div>
            <dt className="text-xs text-gray-400">Priority</dt>
            <dd className="mt-1">
              <Badge kind="priority" value={t.priority} />
            </dd>
          </div>
          <div>
            <dt className="text-xs text-gray-400">Created by</dt>
            <dd>{userName(t.created_by)}</dd>
          </div>
          <div>
            <dt className="text-xs text-gray-400">Assigned to</dt>
            <dd>{userName(t.assigned_to)}</dd>
          </div>
          <div>
            <dt className="text-xs text-gray-400">Created at</dt>
            <dd>{new Date(t.created_at).toLocaleString()}</dd>
          </div>
        </dl>
        {t.status === "rejected" && t.rejection_reason && (
          <p className="mt-3 rounded bg-red-50 p-2 text-sm text-red-700">
            Rejection reason: {t.rejection_reason}
          </p>
        )}
      </section>

      {actionError && (
        <p className="rounded bg-red-50 p-2 text-sm text-red-700" role="alert">
          {actionError}
        </p>
      )}

      {t.status === "pending_approval" && (isAdmin || isLeader) && t.created_by.id !== user?.id && (
        <section className="rounded-lg bg-white p-4 shadow">
          <h3 className="mb-2 font-semibold">Approver decision</h3>
          <div className="flex gap-2">
            <Button
              size="sm"
              variant="primary"
              onClick={() =>
                runAction(
                  () => decide.mutateAsync({ ticketId: t.id, action: "approve" }),
                  `Ticket #${t.id} approved`,
                )
              }
            >
              Approve
            </Button>
            <Button
              size="sm"
              variant="destructive"
              onClick={() => setRejecting(true)}
            >
              Reject…
            </Button>
          </div>
          <Modal
            open={rejecting}
            onClose={() => setRejecting(false)}
            title={`Reject ticket #${t.id}`}
          >
            <form
              onSubmit={(e) => {
                e.preventDefault();
                runAction(
                  async () => {
                    await decide.mutateAsync({
                      ticketId: t.id,
                      action: "reject",
                      reason: reason || undefined,
                    });
                    setRejecting(false);
                    setReason("");
                  },
                  `Ticket #${t.id} rejected`,
                );
              }}
              className="space-y-4"
            >
              <p className="text-sm text-gray-600">
                Provide an optional reason for rejection:
              </p>
              <input
                aria-label="Rejection reason"
                placeholder="Reason (optional)"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                maxLength={500}
                className="w-full rounded border px-3 py-2 text-sm"
              />
              <div className="flex justify-end gap-2 pt-2">
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => setRejecting(false)}
                >
                  Cancel
                </Button>
                <Button
                  type="submit"
                  variant="destructive"
                  loading={decide.isPending}
                >
                  Confirm reject
                </Button>
              </div>
            </form>
          </Modal>
        </section>
      )}

      {canAssign && !["pending_approval", "done", "rejected"].includes(t.status) && (
        <section className="rounded-lg bg-white p-4 shadow">
          <h3 className="mb-2 font-semibold">Assignment</h3>
          <div className="flex items-center gap-2">
            <select
              aria-label="Assignee"
              value={assigneeId}
              onChange={(e) => setAssigneeId(e.target.value)}
              className="rounded border px-2 py-1.5 text-sm"
            >
              <option value="">Select Support member…</option>
              {(members.data ?? []).map((m) => (
                <option key={m.id} value={m.id}>
                  {m.full_name}
                </option>
              ))}
            </select>
            <Button
              size="sm"
              variant="primary"
              disabled={!assigneeId}
              onClick={() =>
                runAction(
                  async () => {
                    await assign.mutateAsync({
                      ticketId: t.id,
                      assigneeId: Number(assigneeId),
                    });
                    setAssigneeId("");
                  },
                  t.assigned_to
                    ? `Ticket #${t.id} reassigned`
                    : `Ticket #${t.id} assigned`,
                )
              }
            >
              {t.assigned_to ? "Reassign" : "Assign"}
            </Button>
          </div>
        </section>
      )}

      {canChangeStatus && nextStatuses.length > 0 && (
        <section className="rounded-lg bg-white p-4 shadow">
          <h3 className="mb-2 font-semibold">Change status</h3>
          <div className="flex gap-2">
            {nextStatuses.map((s) => (
              <Button
                key={s}
                size="sm"
                variant="secondary"
                onClick={() =>
                  runAction(
                    () =>
                      changeStatus.mutateAsync({
                        ticketId: t.id,
                        toStatus: s,
                      }),
                    `Ticket #${t.id} status changed to ${s.replace("_", " ")}`,
                  )
                }
              >
                → {s.replace("_", " ")}
              </Button>
            ))}
          </div>
        </section>
      )}

      <section className="rounded-lg bg-white p-4 shadow">
        <h3 className="mb-3 font-semibold">History</h3>
        {history.isLoading && <p className="text-sm text-gray-500">Loading…</p>}
        <ol className="space-y-3">
          {(history.data ?? []).map((e) => (
            <li key={e.id} className="border-l-2 border-gray-200 pl-3 text-sm">
              <p>
                <span className="font-medium">{EVENT_LABEL[e.event_type]}</span>{" "}
                by {e.actor ? userName(e.actor) : "system"}
                <span className="ml-2 text-xs text-gray-400">
                  {new Date(e.created_at).toLocaleString()}
                </span>
              </p>
              <p className="text-xs text-gray-500">
                {e.from_status && e.to_status && (
                  <span>
                    {e.from_status.replace("_", " ")} →{" "}
                    {e.to_status.replace("_", " ")}
                  </span>
                )}
                {e.previous_assignee !== null && e.previous_assignee !== undefined && (
                  <span>
                    {userName(e.previous_assignee)} →{" "}
                  </span>
                )}
                {e.new_assignee && <span>{userName(e.new_assignee)}</span>}
              </p>
              {e.reason && (
                <p className="mt-1 text-xs italic text-gray-600">“{e.reason}”</p>
              )}
              {e.event_type === "ai_assigned" &&
                e.detail &&
                "recommended_member_id" in e.detail && (
                  <div className="mt-2 space-y-1 rounded bg-blue-50 p-2 text-xs text-gray-700">
                    <p>
                      <span className="font-medium">Recommendation</span> —
                      model {e.detail.model} ·{" "}
                      {formatPercent(e.detail.confidence)} confidence
                    </p>
                    <p className="italic">“{e.detail.reasoning}”</p>
                    {e.detail.ranked_alternatives.length > 0 && (
                      <ul className="list-disc pl-4">
                        {e.detail.ranked_alternatives.map((alt) => (
                          <li key={alt.member_id}>
                            Member #{alt.member_id} —{" "}
                            {formatPercent(alt.confidence)}: {alt.reason}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                )}
              {e.event_type === "ai_fallback" && (
                <p className="mt-2 rounded bg-amber-50 p-2 text-xs text-amber-800">
                  Manual assignment available
                  {e.detail && "reason" in e.detail
                    ? ` — AI fallback: ${e.detail.reason}`
                    : ""}
                </p>
              )}
            </li>
          ))}
        </ol>
      </section>

      <CommentThread ticketId={t.id} />
    </div>
  );
}
