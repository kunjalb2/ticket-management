import type { TicketStatus } from "../../../api/client";

/**
 * Drag-affordance map for the Support board (feature 009, research D6).
 *
 * A typed presentation constant mirroring the backend's
 * `ticket_state_machine.TRANSITIONS` restricted to the four actionable
 * board statuses. Cosmetic affordance ONLY — the server remains the single
 * enforcement point for every mutation; a stale or wrong affordance at
 * worst produces the existing 409/403, which the optimistic UI reverts on
 * (spec FR-009/FR-014).
 */
export const SUPPORT_BOARD_STATUSES = [
  "open",
  "in_progress",
  "on_hold",
  "done",
] as const;

export type SupportBoardStatus = (typeof SUPPORT_BOARD_STATUSES)[number];

export const ALLOWED_TARGETS: Record<SupportBoardStatus, TicketStatus[]> = {
  open: ["in_progress"],
  in_progress: ["on_hold", "done"],
  on_hold: ["in_progress", "done"],
  done: [],
};

/** All six statuses in journey order — the read-only member board. */
export const MEMBER_BOARD_STATUSES = [
  "pending_approval",
  "open",
  "in_progress",
  "on_hold",
  "done",
  "rejected",
] as const;

/** Human labels per status, shared by both board variants. */
export const STATUS_LABELS: Record<string, string> = {
  pending_approval: "Pending Approval",
  open: "Open",
  in_progress: "In Progress",
  on_hold: "On Hold",
  done: "Done",
  rejected: "Rejected",
};
