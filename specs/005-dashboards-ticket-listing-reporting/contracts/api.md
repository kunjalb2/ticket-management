# HTTP API Contract: Dashboards, Ticket Listing & Reporting

**Feature**: `005-dashboards-ticket-listing-reporting` | **Date**: 2026-10-31

Additive contract on top of `specs/003-ticket-lifecycle/contracts/api.md`
(Constitution IV). The live OpenAPI schema at `/openapi.json` is generated
from this design; the frontend's TypeScript types are regenerated from
that schema (`npm run generate-api`). Auth, error, and role conventions are
identical to the 003 contract.

**Conventions**

- Base path: `/api`; session-cookie auth; 401/403/409/422 semantics as in
  003. All scoping is enforced server-side; query values can never widen
  the caller's visibility (FR-008).
- Roles: `super_admin`, `team_leader`, `team_member` (001). "Support Team
  Leader" = team_leader leading the Support team; "Support Team member" =
  active user whose team is Support (003 research D1/D6).
- **No endpoints in this feature mutate state.**

## Types

`Ticket` gains one field (003 shape otherwise unchanged):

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
  "created_at": "2026-10-30T10:15:00",
  "updated_at": "2026-10-30T11:02:00"
}
```

`StatusCounts`:

```json
{
  "total": 42,
  "open": 8,
  "pending_approval": 3,
  "in_progress": 12,
  "on_hold": 5,
  "done": 10,
  "rejected": 4
}
```

`Dashboard` — one object, sections present per the caller's role/team
(absent sections are `null`):

```json
{
  "super_admin": {
    "status_counts": { ...StatusCounts },
    "pending_approvals": 3,
    "team_stats": [
      { "team": { "id": 1, "name": "Support" }, "status_counts": { ...StatusCounts } }
    ],
    "member_workload": [
      {
        "member": { "id": 9, "full_name": "Sam Osei", "role": "team_member" },
        "assigned_open": 4,
        "completed": 11,
        "avg_completion_hours": 26.5
      }
    ]
  } | null,
  "team_leader": {
    "team_status_overview": { ...StatusCounts },
    "raised_count": 18,
    "pending_queue": [ ...Ticket ],
    "decision_history": [
      {
        "ticket_id": 7,
        "decision": "approved",
        "reason": null,
        "decided_at": "2026-10-30T09:41:00"
      }
    ]
  } | null,
  "team_member": {
    "my_tickets": [ ...Ticket ],
    "status_counts": { ...StatusCounts },
    "awaiting_response_count": 2,
    "recent_activity": [
      {
        "ticket_id": 3,
        "event_type": "status_changed",
        "actor": { "id": 9, "full_name": "Sam Osei", "role": "team_member" },
        "from_status": "open",
        "to_status": "in_progress",
        "created_at": "2026-10-30T11:02:00"
      }
    ]
  } | null,
  "support_member": {
    "assigned_by_status": { ...StatusCounts },
    "assigned_by_priority": { "low": 1, "medium": 2, "high": 3, "critical": 0 }
  } | null
}
```

Section presence matrix (server decides; FR-001/FR-006):

| Caller | super_admin | team_leader | team_member | support_member |
|--------|-------------|-------------|-------------|----------------|
| Super Admin | ✓ | null | null | null |
| Team Leader (incl. Support Team Leader) | null | ✓ | null | only if their *own* team is Support |
| Team Member | null | null | ✓ | only if their team is Support |

`team_leader.decision_history` items: `{ ticket_id, decision:
"approved"|"rejected", reason: string|null, decided_at }`, newest first.
`team_member.recent_activity` items: `{ ticket_id, event_type, actor:
ActorSummary|null, from_status, to_status, created_at }`, newest first,
capped at 20; AI `detail` payloads are never included (003 FR-016/FR-017
govern where detail is visible — the ticket history endpoint).

## Endpoints

### GET /api/dashboard

Any authenticated user (401 otherwise).

- 200: `Dashboard` — every figure scoped to the caller per the matrix
  above and data-model.md's scoping rules. Computed at read time; no
  caching guarantees beyond a normal request lifetime.

### GET /api/tickets (extended)

Same auth and scoped visibility as 003, with the leader-scope extension
(research D2):

- `super_admin`, Support Team Leader: all tickets
- other `team_leader`: tickets raised by members of teams they lead,
  **plus** tickets they created or are assigned to
- `team_member`: tickets they created or are assigned to (unchanged)

Query parameters — all optional, all AND-composed, applied **after**
scoping:

| Param | Values | Notes |
|-------|--------|-------|
| `q` | free text | case-insensitive `LIKE %q%` on description; exact `id = n` match when `q` parses as an integer (OR of the two match modes) (research D5) |
| `status` | TicketStatus | unchanged from 003 |
| `priority` | low / medium / high / critical | new |
| `category_id` | int | new |
| `assigned_to` | user id | unchanged from 003 |
| `created_by` | user id | unchanged from 003 |
| `team_id` | team id | new — filters by the creator's team |
| `created_from` | ISO date | new — created_at ≥ start of day, inclusive |
| `created_to` | ISO date | new — created_at ≤ end of day, inclusive |
| `sort` | priority / created_at / updated_at | new — default `created_at` (003 behavior) |
| `order` | asc / desc | new — default `desc` |

- 200: `Ticket[]` — the scoped set satisfying every supplied filter.
  `sort=priority` orders by severity rank via CASE (critical > high >
  medium > low; research D4); every sort tie-breaks deterministically by
  `created_at DESC, id DESC` (within an asc sort: `created_at ASC, id
  DESC` — the newest ticket wins ties, matching 003's list order).
- 422: unknown `sort`/`order`/enum values, malformed dates, or
  `created_from` after `created_to`.

No pagination in this feature (research D8).

### Filter option lists (no new endpoints)

The frontend populates Team and Assigned Member dropdowns from the
existing `GET /api/teams`, `GET /api/teams/{team_id}/members`, and
`GET /api/users` endpoints, offering options per the caller's role
(FR-016). The server-side scope remains authoritative regardless of which
values are requested (research D10).
