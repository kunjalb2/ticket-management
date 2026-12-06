# HTTP API Contract: Ticket Lifecycle

**Feature**: `003-ticket-lifecycle` | **Date**: 2026-10-30

The authoritative contract for frontend↔backend interaction
(Constitution IV). The live OpenAPI schema at `/openapi.json` is generated
from this design; the frontend's TypeScript types are regenerated from that
schema (`npm run generate-api`). Auth, error, and role conventions are
identical to `specs/001-user-team-management/contracts/api.md` and
`specs/002-issue-category-management/contracts/api.md`.

**Conventions**

- Base path: `/api`
- Auth: session cookie (001 research D1). 401 = not signed in / session
  invalid; 403 = signed in but insufficient role or not the permitted actor
  for this ticket; 409 = state conflict (terminal status, illegal
  transition, unassignable target, missing approver configuration).
- Errors: `{ "detail": string }` with appropriate 4xx status. Illegal
  transition errors name the legal transitions from the current status
  (SC-003).
- Every endpoint validates role **and** per-ticket actor rules server-side;
  client-side hiding of UI is convenience only.
- Roles: `super_admin`, `team_leader`, `team_member` (001). "Support Team
  Leader" = a team_leader leading the Support team (research D1);
  "Support Team member" = an active user whose team is the Support team
  (research D6).

## Types

`Ticket`:

```json
{
  "id": 1,
  "category": { "id": 2, "name": "Bug", "needs_approval": true },
  "description": "Login fails after password reset",
  "priority": "high",
  "status": "in_progress",
  "created_by": { "id": 5, "full_name": "Riya Patel", "role": "team_member" },
  "assigned_to": { "id": 9, "full_name": "Sam Osei", "role": "team_member" } | null,
  "rejection_reason": null,
  "created_at": "2026-10-30T10:15:00"
}
```

`TicketHistoryEntry` (chronological; fields populated per the matrix in
data-model.md):

```json
{
  "id": 4,
  "event_type": "status_changed",
  "actor": { "id": 9, "full_name": "Sam Osei", "role": "team_member" },
  "from_status": "in_progress",
  "to_status": "on_hold",
  "previous_assignee": null,
  "new_assignee": null,
  "reason": null,
  "created_at": "2026-10-30T11:02:00"
}
```

## Endpoints

### POST /api/tickets

Any authenticated user (FR-001 — leaders and admins may raise tickets as
requesters; research D10).

Request: `{ "category_id": int, "description": string (required, 1–2000
after trim), "priority": "low" | "medium" | "high" | "critical" }`

- 201: `Ticket`. Initial status per the category's live `needs_approval`
  flag: `pending_approval` when true, `open` when false (FR-003). A
  `created` history entry is written (FR-004).
- 409: category is deactivated (FR-002)
- 404: unknown category_id
- 422: missing/blank description, missing priority, priority outside the
  four values (FR-002)

### GET /api/tickets

Any authenticated user; results scoped by visibility (research D6):

- `super_admin` and Support Team Leader: all tickets
- everyone else: tickets they created or are assigned to

Query: `?status=<TicketStatus>` (optional, single value),
`?assigned_to=<user_id>`, `?created_by=<user_id>` (optional filters; the
approver's queue is `?status=pending_approval`).

- 200: `Ticket[]`, newest first (FR-026)
- 422: unknown filter values

### GET /api/tickets/{ticket_id}

Any authenticated user within visibility for that ticket (research D6).

- 200: `Ticket` — includes `rejection_reason` when rejected (FR-009) and
  the creator/assignee user summaries
- 403: signed in but ticket outside the caller's visibility
- 404: unknown ticket

### GET /api/tickets/{ticket_id}/history

Same visibility as detail (FR-024).

- 200: `TicketHistoryEntry[]` in chronological order (ties broken by id) —
  creation, approval/rejection (with reason), assignment/reassignment
  (previous/new assignee), status changes (from/to), each with actor and
  timestamp (FR-023). Entries can never be modified or removed via the API —
  no such endpoint exists (FR-022).
- 403 / 404: as detail

### POST /api/tickets/{ticket_id}/approve

Designated approver only: a team_leader currently leading the Support team
(research D1), **excluding the ticket's creator** (FR-008, research D10).
*2026-11 amendment (approve-reject-permission-model)*: `super_admin` is a
full override and may approve any ticket regardless of approver
configuration; the ticket's creator is still never allowed to decide their
own ticket.

- 200: `Ticket` with status `open` (FR-006); an `approved` history entry is
  written (FR-010)
- 403: caller is not a designated approver (and not `super_admin`), or is
  the ticket's creator (FR-008, as amended)
- 409: ticket is not in `pending_approval` (illegal transition, SC-003)
- 409: no designated approver is configured (Support team has no active
  leader — configuration error, research D1; never raised for
  `super_admin`)

### POST /api/tickets/{ticket_id}/reject

Same actor rules as approve. Request: `{ "reason"?: string (≤500) }` —
optional (FR-007).

- 200: `Ticket` with status `rejected` and `rejection_reason` set when
  given; a `rejected` history entry carrying the reason is written
  (FR-007, FR-010)
- 403 / 409: as approve

### POST /api/tickets/{ticket_id}/assign

Role: `super_admin` or Support Team Leader (FR-014). Request:
`{ "assignee_id": int }`.

Assigns an unassigned ticket or reassigns an already-assigned one in a
workable status (`open`, `in_progress`, `on_hold` — FR-012/FR-013).
**Never changes `status`** (spec assumption). Single self-contained
operation — the seam where the future AI-selection spec plugs in;
recommendations remain advisory pending a human actor (FR-016,
Constitution VII, research D7). An `assigned` (first time) or `reassigned`
history entry with previous/new assignee is written (FR-015).

- 200: `Ticket` with `assigned_to` updated
- 403: caller is not `super_admin` / Support Team Leader (FR-014)
- 404: unknown assignee_id
- 409: assignee is not an active Support Team member (FR-013)
- 409: ticket is in `pending_approval`, `rejected`, or `done` (FR-013)

### POST /api/tickets/{ticket_id}/status

Actor: the ticket's assigned member, or a `super_admin` (FR-019; a
deactivated former assignee is rejected — spec edge case). Request:
`{ "to_status": TicketStatus }`.

Validated against the state machine (FR-018) inside a row-locked
transaction (research D4). A `status_changed` history entry with from/to
statuses is written (FR-021).

- 200: `Ticket` with the new status
- 403: caller is neither the assigned member nor a `super_admin` (FR-019)
- 409: transition not in FR-018 — message names the legal transitions from
  the current status; covers terminal statuses `done`/`rejected` (FR-020,
  SC-003)

## Role / actor matrix (integration-test checklist)

| Action | super_admin | Support Team Leader | other team_leader | Support member | other member |
|--------|-------------|---------------------|-------------------|----------------|--------------|
| Create ticket | ✔ | ✔ | ✔ | ✔ | ✔ |
| List (scope) | all | all | created-or-assigned | created-or-assigned | created-or-assigned |
| Approve/Reject | ✔ any ticket (2026-11 amendment) | ✔ any ticket, unless creator | ✔ creator's-team tickets only | ✖ | ✖ |
| Assign/Reassign | ✔ | ✔ | ✖ | ✖ | ✖ |
| Status change | any ticket | only if assigned | only if assigned | only if assigned (own tickets) | only if assigned |
| History read | visibility rule | visibility rule | visibility rule | visibility rule | visibility rule |

## Out of contract (deliberately absent)

- No endpoint updates or deletes history entries (FR-022).
- No endpoint transitions a ticket outside the FR-018 edge list.
- No ticket delete endpoint — tickets are never removed.
- No AI/automated assignment endpoint — the future spec adds it upstream of
  `/assign` without changing this contract (FR-016).
