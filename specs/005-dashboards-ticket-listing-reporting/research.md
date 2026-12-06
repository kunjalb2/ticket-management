# Research: Dashboards, Ticket Listing & Reporting

**Feature**: `005-dashboards-ticket-listing-reporting` | **Date**: 2026-10-31

All unknowns below were resolved by reading the current codebase
(`backend/app/**`, `frontend/src/**`) and the prior feature artifacts
(`specs/001…004`). No open questions remain.

## D1 — Role model: how the spec's four personas map to the code

**Decision**: Build against the three stored roles (`super_admin`,
`team_leader`, `team_member` in `app/models/base.py:UserRole`) and derive
the spec's personas exactly as 003/004 already do:

- **Super Admin** = `role == super_admin`.
- **Support Team Leader** = a `team_leader` leading the team named
  "Support" (case-insensitive), via the `team_leaders` junction — reuse the
  existing `_is_support_leader` / `SUPPORT_TEAM_NAME` pattern.
- **Support Team member** = an active user whose `team` is the Support team.
- **Team Leader** (regular) = a `team_leader` whose led teams do not
  include Support (or, for scoping, per led team).
- **Team Member** = `role == team_member` not in the Support team.

**Rationale**: Adding a fourth enum role would be a schema + backfill
migration with zero new information — the Support-team context is already
first-class (003 research D1, 004 research D6). Spec assumption "roles come
from 001–003 unchanged" mandates this.

**Alternatives considered**: a dedicated `support_member` role (rejected:
redundant with team membership, requires migration and backfill); a
`is_support` boolean on User (rejected: derivable data, denormalization
risk).

## D2 — Shared-list visibility scope: reconciling the spec with 003's rule

**Decision**: Evolve the list scope additively; never narrow any existing
role's visibility:

- `super_admin`, Support Team Leader → all tickets (unchanged, 003 D6).
- `team_leader` (regular) → **extends 003**: tickets they created, are
  assigned, *or that were raised by members of any team they lead*. This
  delivers the spec's "Team Leader sees their team's tickets" while keeping
  every ticket the leader could already see.
- `team_member` → unchanged 003 rule: tickets created by or assigned to
  them. For a Support member this is a superset of the spec's "assigned to
  them" (they also keep sight of tickets they raised) — narrowing would be
  a regression against 003's shipped behavior and its role-matrix tests.

**Rationale**: SC-001 constrains dashboards to exactly the spec's scopes;
FR-008 constrains the list to "permission scope". The additive union
satisfies FR-008 (nothing outside scope is visible) without revoking 003
visibility. Regression tests in `test_role_matrix.py` lock the union per
role.

**Alternatives considered**: implementing the spec's scope literally
(rejected: silently hides a member's own raised tickets and a leader's own
assignments — a regression); keeping 003's scope and putting team scope
only on dashboards (rejected: violates FR-008's "Team Leader sees their
team's tickets" in the shared list).

## D3 — Dashboard API shape: one endpoint, role-discriminated payload

**Decision**: A single `GET /api/dashboard` whose response is a Pydantic
model with role-gated sections: `super_admin` gets the org section,
a `team_leader` gets the leader section (team overview + pending queue +
decision history), a `team_member` gets the raised-tickets section, and a
Support-team member additionally gets the assigned-work section
(status groups + priority breakdown). Sections absent for the caller's
role are `null`/omitted.

**Rationale**: One fetch per page load, one contract, one authorization
point; the sections share inputs (status counts) so separate endpoints
would re-query the same rows. Constitution I: fewer moving parts. The
payload is typed per section (Constitution II), and the frontend renders
whichever sections are present — no client-side role branching beyond
presentation.

**Alternatives considered**: four per-role endpoints (rejected: four
contracts, four round trips, duplicated scoping logic); one generic
aggregation endpoint with client-side assembly (rejected: leaks scoping
decisions into the client, violating Constitution IV).

## D4 — Priority sorting mechanism

**Decision**: Order with an explicit SQL `CASE` expression mapping
`low→1, medium→2, high→3, critical→4` (asc/desc selectable), tie-broken by
`created_at DESC, id DESC`. Never rely on MySQL's native ENUM index order.

**Rationale**: The spec (FR-014) requires severity order and a
deterministic tie-break. MySQL ENUM columns do sort by definition index,
but relying on that is implicit, dialect-fragile, and invisible to anyone
reordering the enum; a CASE expression states intent. `id` in the
tie-break makes the order fully deterministic (created_at has
second-resolution).

**Alternatives considered**: a stored `priority_rank` integer column
(rejected: schema migration + sync burden for derivable data); relying on
ENUM index order (rejected above).

## D5 — Search semantics

**Decision**: `?q=<text>` matches case-insensitively against description
(`LIKE %term%`) and against the ticket ID when `q` parses as an integer
(exact `id = n`). Whitespace-only `q` is treated as absent (FR/edge case).
Composes with every filter via AND.

**Rationale**: "Search by Ticket ID or Description" (FR-009). An
integer-valued q that also appears in some description still matches both
paths (OR between the two match modes), then ANDs with other filters.
MySQL's default utf8mb4 collation gives case-insensitive LIKE for free —
no function-wrapped predicate that would defeat the existing indexes.

**Alternatives considered**: full-text index (rejected: volume is
hundreds of tickets; YAGNI); prefix-only ID match (rejected: users paste
whole IDs).

## D6 — Aggregation strategy (dashboards & reporting)

**Decision**: All aggregates are read-time SQL over `tickets` and
`ticket_history`, scoped first, aggregated second:

- Status counts: one `GROUP BY status` over the scoped ticket set.
- Team stats: join tickets → creator → team, `GROUP BY team_id, status`.
- Member workload: `GROUP BY assigned_to` for open/assigned counts;
  completed counts from `GROUP BY` over done tickets.
- Average completion time: per member, pair each done ticket's last
  assignment event (from `ticket_history` where
  `new_assignee_id = member`) with its `to_status = done` transition
  timestamp; average elapsed time in Python over the (small) completed set.
- Pending approvals: count of `status = pending_approval` (org-wide for
  admin; within leader scope for the queue list).
- Activity feed / decision history: indexed
  `ticket_history.created_at, id` queries (existing
  `ix_ticket_history_created_at_id`), newest first, role-scoped to the
  member's tickets / the leader's decided tickets.

No caching layer, no materialized counters (Constitution I; SC-004's
hundreds-of-tickets volume is trivially served by direct aggregation).

**Alternatives considered**: materialized summary tables (rejected: write
paths in 003/004 would each need updating — high coupling for no current
need); ORM-free raw SQL (rejected: loses typed model boundary,
Constitution VI).

## D7 — Filter parameter design for `GET /api/tickets`

**Decision**: Additive query params on the existing endpoint:
`q` (search), `priority` (single value), `category_id`, `team_id`,
`created_from` / `created_to` (inclusive date bounds, either may be
omitted), `sort` ∈ {`priority`, `created_at`, `updated_at`} with
`order` ∈ {`asc`, `desc`} (default unchanged: `created_at` desc). Existing
`status` / `assigned_to` / `created_by` params keep their meaning. Every
param composes via AND after scope application.

**Rationale**: One endpoint, additive and non-breaking (Constitution IV);
matches the spec's "shared view". Inclusive bounds are the least
surprising date-range convention for a business user.

**Alternatives considered**: a new `/api/tickets/search` endpoint
(rejected: two list contracts to keep in sync); comma-separated multi-value
filters (rejected: spec defines single-value filters; YAGNI).

## D8 — Pagination: deferred

**Decision**: No pagination in this feature; the list returns all scoped
matches.

**Rationale**: The spec defines no pagination requirement and SC-004's
volume is "hundreds of tickets". Adding it now would be speculative
generality (Constitution I). Revisit when volume or UI virtualization
demands it — the endpoint's query-param shape can absorb `limit`/`offset`
additively later.

## D9 — Response contract changes

**Decision**: Exactly two contract changes, both additive: `TicketOut`
gains `updated_at` (needed for the "Last Updated" sort/display; the column
already exists via `TimestampMixin`), and the new `GET /api/dashboard`.
Frontend regenerates `src/api/schema.d.ts` from `/openapi.json`
(`npm run generate-api`), keeping generated types as the single source of
truth (Constitution II/IV).

**Alternatives considered**: a separate `TicketListItem` schema without
`updated_at` (rejected: duplicate shape to maintain for no benefit).

## D10 — Filter option lists (FR-016)

**Decision**: Reuse existing endpoints — `GET /api/teams` (existing role
gating), `GET /api/teams/{id}/members`, and `GET /api/users` — for populating
the Team/Assigned Member filter dropdowns; statuses/priorities/categories
come from the regenerated schema enums and the existing categories endpoint.
The *frontend* offers options per role; the *server* remains the enforcer
(scoping cannot be widened by any filter value — FR-008/edge case, verified
by a test that passes out-of-scope `team_id`/`assigned_to` values and
asserts the scoped result set).

**Alternatives considered**: a dedicated `/api/filter-options` endpoint
(rejected: duplicates data the existing endpoints already serve, gated by
the same roles).
