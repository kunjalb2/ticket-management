# Data Model: Dashboards, Ticket Listing & Reporting

**Feature**: `005-dashboards-ticket-listing-reporting` | **Date**: 2026-10-31

**No new tables, columns, or migrations.** Every view in this feature is a
read-time projection over the entities shipped by 001–004. This document
defines those projections (the "derived" entities from the spec), the
scoping rule each obeys, and the validation rules the API enforces.

## Source entities (read, unchanged)

- **Ticket** (`tickets`, 003) — `id`, `category_id`, `description`,
  `priority` (low/medium/high/critical), `status`
  (open/pending_approval/in_progress/on_hold/done/rejected), `created_by`,
  `assigned_to` (nullable), `rejection_reason`, `created_at`, `updated_at`.
  Existing indexes used here: `ix_tickets_status`,
  `ix_tickets_assigned_to`, `ix_tickets_created_by`,
  `ix_tickets_category_id`.
- **TicketHistory** (`ticket_history`, 003/004) — append-only event log;
  `event_type`, `actor_id`, `from_status`/`to_status`,
  `previous_assignee_id`/`new_assignee_id`, `reason`, `detail` (AI payload),
  `created_at`. Existing indexes used here:
  `ix_ticket_history_ticket_id`, `ix_ticket_history_created_at_id`.
- **User** (`users`, 001) — `role` (super_admin/team_leader/team_member),
  `team_id`, `is_active`.
- **Team** (`teams` + `team_leaders` junction, 001) — leadership is a
  many-to-many; "Support" team identity is by case-insensitive name
  (`SUPPORT_TEAM_NAME`).
- **Category** (`categories`, 002) — `needs_approval` flag unchanged;
  categories only ever deactivate (rows persist), so historical tickets
  keep their category for filtering/reporting.

## Derived read models (new Pydantic schemas, not persisted)

### StatusCounts

Counts per status over some scoped ticket set: `open`, `pending_approval`,
`in_progress`, `on_hold`, `done`, `rejected`, plus `total`. Validation:
counts are non-negative integers; `total` equals their sum.

### SuperAdminDashboard

| Field | Source | Scope |
|-------|--------|-------|
| `status_counts` | GROUP BY status over tickets | all tickets |
| `pending_approvals` | count where status = pending_approval | all tickets |
| `team_stats[]` | join creator → team, GROUP BY team_id + status | one row per team (teams with no tickets appear with zeros) |
| `member_workload[]` | GROUP BY assigned_to / history pairing | active Support-team members only |

`MemberWorkload`: `{ member: ActorSummary, assigned_open: int, completed: int, avg_completion_hours: float | None }`.
`avg_completion_hours` is `null` for members with zero completed tickets.
Completion time = elapsed time from the ticket's last assignment event
(fallback: creation) to its `to_status = done` history event (research D6).

### TeamLeaderDashboard

| Field | Source | Scope |
|-------|--------|-------|
| `team_status_overview` | StatusCounts | tickets raised by members of teams the caller leads |
| `raised_count` | count | same scope |
| `pending_queue[]` | `TicketOut[]`, status = pending_approval, newest first | same scope |
| `decision_history[]` | history events `approved`/`rejected` where `actor_id` = caller | caller's decisions, newest first |

`DecisionHistoryItem`: `{ ticket_id: int, decision: "approved" | "rejected", reason: str | None, decided_at: datetime }`.

### TeamMemberDashboard (raised-tickets view)

| Field | Source | Scope |
|-------|--------|-------|
| `my_tickets[]` | `TicketOut[]` | created by caller, newest first |
| `status_counts` | StatusCounts | same scope |
| `awaiting_response_count` | count where status = open and assigned_to is null | caller's raised tickets |
| `recent_activity[]` | history events on caller's raised tickets, newest first, capped at 20 | caller's raised tickets |

`ActivityFeedItem`: `{ ticket_id: int, event_type, actor: ActorSummary | None, from_status, to_status, created_at }` — the AI-detail payload is **never** included here (detail visibility stays governed by 003's FR-016/FR-017).

### SupportMemberDashboard (assigned-work view)

Included in the payload for any active Support-team member (in addition to
their role's base section — a Support member keeps their raised-tickets or
leader view).

| Field | Source | Scope |
|-------|--------|-------|
| `assigned_by_status` | StatusCounts + new/pending group | tickets assigned to caller; `new` = open (assigned, work not started) |
| `assigned_by_priority` | counts per low/medium/high/critical | tickets assigned to caller (workable: open/in_progress/on_hold) |

### TicketListItem (extended `TicketOut`)

`TicketOut` gains `updated_at: datetime`. Non-breaking additive change
(research D9); sort key for "Last Updated".

## Scoping rules (the security boundary)

One function per scope, each applied *before* any filter/sort:

1. **All-tickets scope** — `super_admin` or Support Team Leader.
2. **Leader scope** — tickets where creator's `team_id` ∈ teams the caller
   leads, **union** caller-created, **union** caller-assigned (additive
   extension of 003's rule; research D2).
3. **Member scope** — `created_by = caller` OR `assigned_to = caller`
   (unchanged 003 rule).

No filter value can move a ticket across scopes: an out-of-scope
`team_id`/`assigned_to` filter simply yields zero rows (FR-008, verified by
test).

## State transitions

None — this feature is read-only over the 003 state machine. No history
row is ever written here.

## Validation rules introduced

- `sort` accepts only `priority` | `created_at` | `updated_at`; anything
  else → 422.
- `order` accepts only `asc` | `desc`; anything else → 422.
- `created_from` / `created_to` accept ISO dates; `created_from`
  (inclusive) and `created_to` (inclusive end-of-day); a `created_from`
  after `created_to` → 422 with a clear message.
- `q` is trimmed; empty-after-trim means no search (edge case).
- Dashboard endpoint requires authentication (401 otherwise); its payload
  is fully determined server-side by the caller's role/team (FR-001/FR-006).
