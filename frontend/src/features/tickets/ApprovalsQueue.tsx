import { useState, type FormEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import { type Ticket } from "../../api/client";
import { Modal } from "../../components/ui/Modal";
import { Button } from "../../components/ui/Button";
import { Badge } from "../../components/ui/Badge";
import { Pagination } from "../../components/ui/Pagination";
import { useDecideTicket, useTickets } from "./hooks";
import { useToast } from "../../components/ui/Toast";
import { findSupportTeam } from "./supportTeam";
import { useAuth } from "../../auth/AuthContext";
import { Search } from "lucide-react";

/**
 * The approver's working set: `?status=pending_approval`, visibility-scoped
 * server-side (research D6). The no-approver notice reflects the 409 the API
 * returns when decisions are attempted (research D1).
 */
export default function ApprovalsQueue() {
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const tickets = useTickets({ status: "pending_approval" });
  const decide = useDecideTicket();
  const { show } = useToast();
  const [modalError, setModalError] = useState<string | null>(null);
  const [approvingTicket, setApprovingTicket] = useState<Ticket | null>(null);
  const [rejectingTicket, setRejectingTicket] = useState<Ticket | null>(null);
  const [reason, setReason] = useState("");

  const q = searchParams.get("q") ?? "";
  const pageParam = Number(searchParams.get("page") ?? 1);
  const page = !isNaN(pageParam) && pageParam >= 1 ? pageParam : 1;

  function updateSearch(newQ: string) {
    const next = new URLSearchParams(searchParams);
    if (newQ.trim()) {
      next.set("q", newQ.trim());
    } else {
      next.delete("q");
    }
    next.set("page", "1");
    setSearchParams(next, { replace: true });
  }

  function setPage(newPage: number) {
    const next = new URLSearchParams(searchParams);
    if (newPage > 1) {
      next.set("page", String(newPage));
    } else {
      next.delete("page");
    }
    setSearchParams(next, { replace: true });
  }

  const approverConfigured = useQuery({
    queryKey: ["tickets", "approver-configured"],
    queryFn: async () => {
      // Role-aware discovery — leaders use /api/teams/led since GET /api/teams
      // is Super Admin-only (supportTeam.ts).
      return (await findSupportTeam(user?.role)) !== null;
    },
  });

  async function handleConfirmApprove() {
    if (!approvingTicket) return;
    setModalError(null);
    try {
      await decide.mutateAsync({
        ticketId: approvingTicket.id,
        action: "approve",
      });
      show({ kind: "success", message: `Ticket #${approvingTicket.id} approved` });
      setApprovingTicket(null);
    } catch (err: any) {
      const msg = err.message || "Failed to approve ticket";
      setModalError(msg);
      show({ kind: "error", message: msg });
    }
  }

  async function handleConfirmReject(e: FormEvent) {
    e.preventDefault();
    if (!rejectingTicket) return;
    setModalError(null);
    try {
      await decide.mutateAsync({
        ticketId: rejectingTicket.id,
        action: "reject",
        reason: reason || undefined,
      });
      show({ kind: "success", message: `Ticket #${rejectingTicket.id} rejected` });
      setRejectingTicket(null);
      setReason("");
    } catch (err: any) {
      const msg = err.message || "Failed to reject ticket";
      setModalError(msg);
      show({ kind: "error", message: msg });
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <div className="rounded-lg bg-white p-4 shadow">
        <h2 className="font-semibold text-gray-900">Pending approval</h2>
        {approverConfigured.data === false && (
          <p className="mt-2 rounded bg-amber-50 p-2 text-sm text-amber-700">
            No designated approver is configured (no active Support team).
          </p>
        )}
        {tickets.isLoading && <p className="mt-2 text-sm text-gray-500">Loading…</p>}

        {!tickets.isLoading && (tickets.data?.length ?? 0) > 0 && (
          <div className="relative mt-3 mb-2">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-gray-400" />
            <input
              aria-label="Search approvals"
              placeholder="Search pending tickets…"
              value={q}
              onChange={(e) => updateSearch(e.target.value)}
              className="w-full rounded-md border border-gray-300 pl-9 pr-3 py-1.5 text-sm focus:border-blue-500 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
            />
          </div>
        )}

        {(() => {
          const all = tickets.data ?? [];
          const filtered = all.filter((t) => {
            if (!q) return true;
            const query = q.toLowerCase();
            return (
              t.description.toLowerCase().includes(query) ||
              String(t.id).includes(query) ||
              t.category.name.toLowerCase().includes(query)
            );
          });
          const pageSize = 20;
          const total = filtered.length;
          const paginated = filtered.slice((page - 1) * pageSize, page * pageSize);

          return (
            <div>
              <ul className="mt-2 divide-y">
                {paginated.map((t) => (
                  <li key={t.id} className="py-3">
                    <div className="flex items-center justify-between gap-3">
                      <div className="min-w-0">
                        <p className="truncate text-sm">
                          <span className="text-xs text-gray-400">#{t.id}</span>{" "}
                          {t.description}
                        </p>
                        <p className="text-xs text-gray-500">
                          {t.category.name} · {t.priority} · by{" "}
                          {t.created_by.full_name}
                        </p>
                      </div>
                      <div className="flex shrink-0 items-center gap-2">
                        <Badge kind="status" value={t.status} />
                        <Button
                          size="sm"
                          variant="primary"
                          onClick={() => {
                            setModalError(null);
                            setApprovingTicket(t);
                          }}
                        >
                          Approve
                        </Button>
                        <Button
                          size="sm"
                          variant="destructive"
                          onClick={() => {
                            setModalError(null);
                            setRejectingTicket(t);
                            setReason("");
                          }}
                        >
                          Reject…
                        </Button>
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
              {all.length === 0 && (
                <p className="py-3 text-center text-sm text-gray-500">
                  Nothing waiting for approval
                </p>
              )}
              {all.length > 0 && total === 0 && (
                <p className="py-3 text-center text-sm text-gray-500">
                  No approvals matched "{q}"
                </p>
              )}
              <Pagination
                page={page}
                pageSize={pageSize}
                total={total}
                onPageChange={setPage}
              />
            </div>
          );
        })()}
      </div>

      {/* Confirmation Modal for Approve */}
      <Modal
        open={approvingTicket !== null}
        onClose={() => setApprovingTicket(null)}
        title="Confirm Approval"
      >
        <div className="space-y-4">
          {modalError && (
            <p role="alert" className="rounded bg-red-50 p-2 text-sm text-red-600">
              {modalError}
            </p>
          )}
          <p className="text-sm text-gray-600">
            Are you sure you want to approve ticket #{approvingTicket?.id}?
          </p>
          <div className="flex justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setApprovingTicket(null)}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="primary"
              onClick={handleConfirmApprove}
              loading={decide.isPending}
            >
              Confirm
            </Button>
          </div>
        </div>
      </Modal>

      {/* Confirmation Modal for Reject */}
      <Modal
        open={rejectingTicket !== null}
        onClose={() => setRejectingTicket(null)}
        title="Confirm Rejection"
      >
        <form onSubmit={handleConfirmReject} className="space-y-4">
          {modalError && (
            <p role="alert" className="rounded bg-red-50 p-2 text-sm text-red-600">
              {modalError}
            </p>
          )}
          <p className="text-sm text-gray-600">
            Reject ticket #{rejectingTicket?.id}. You may optionally provide a reason:
          </p>
          <div>
            <input
              aria-label="Rejection reason"
              placeholder="Reason (optional)"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              maxLength={500}
              className="mt-1 block w-full rounded border border-gray-300 px-3 py-2 text-sm focus:border-red-500 focus:outline-none focus:ring-1 focus:ring-red-500"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setRejectingTicket(null)}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant="destructive"
              loading={decide.isPending}
            >
              Confirm
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
