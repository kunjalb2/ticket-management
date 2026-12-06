# Data Model: Ticket Lifecycle

**Feature**: `003-ticket-lifecycle` | **Date**: 2026-10-30

Entities below map to the SQLAlchemy 2.0 typed models in
`backend/app/models/ticket.py` and `backend/app/models/ticket_history.py`.
Validation rules are enforced in Pydantic v2 schemas at the API edge;
constraints are enforced in MySQL so nothing can bypass the service layer —
same discipline as 001/002's data-model.md.

## Entity Relationship Overview

```text
User ──┬── created_by ──────┐
       ├── assigned_to ────┤
       └── actor_id ───────┤
                           ▼
Category ── category_id ▶ Ticket ◀── ticket_id ── TicketHistory
            (FK survives           (1..n history       (append-only;
             category               entries per         never updated
             deactivation)          ticket)             or deleted)
```

This feature adds exactly two tables. `tickets` references the existing
`users` (creator, assignee, history actors) and `categories` (research D8 in
002: category rows are never deleted, so the FK survives indefinitely —
FR edge case). `ticket_history` references `tickets`.

## Enums (shared by models and Pydantic schemas — single source of truth)

Defined in `backend/app/models/ticket.py`, mirroring `UserRole` in
`models/base.py` (research D5):

| Enum | Values | Stored as |
|------|--------|-----------|
| `TicketStatus` | `open`, `pending_approval`, `in_progress`, `on_hold`, `done`, `rejected` | native MySQL ENUM(20) |
| `TicketPriority` | `low`, `medium`, `high`, `critical` | native MySQL ENUM(10) |
| `HistoryEventType` | `created`, `approved`, `rejected`, `assigned`, `reassigned`, `status_changed` | native MySQL ENUM(20) |

## Entities

### Ticket

A unit of work raised by a staff member. Table: `tickets`.

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| id | BIGINT PK | auto | Stable reference across the lifecycle |
| category_id | BIGINT FK → categories.id | not null | Active-or-not accepted at read time; creation validates active (FR-002) |
| description | VARCHAR(2000) | not null | Non-empty, trimmed at the schema edge (FR-001) |
| priority | ENUM `TicketPriority` | not null | One of low/medium/high/critical (FR-001) |
| status | ENUM `TicketStatus` | not null | Current lifecycle state (FR-017); initial value set per FR-003 |
| created_by | BIGINT FK → users.id | not null | Creator, recorded at creation (FR-004) |
| assigned_to | BIGINT FK → users.id | null | Null until first assignment; must be an active Support Team member when set (FR-011/FR-013) |
| rejection_reason | VARCHAR(500) | null | Set only by rejection (FR-007); visible to the creator (FR-009) |
| created_at / updated_at | DATETIME | not null | `TimestampMixin`, same as all existing tables |

Indexes: `status` (queue/list filtering), `assigned_to`, `created_by`,
`category_id`.

Validation rules (Pydantic edge):

- category_id: required, must resolve to an **active** category at creation
  (FR-002); inactive references still resolve on read (002's historical
  contract)
- description: required, 1–2000 chars after trimming (FR-001/FR-002)
- priority: required, one of the four enum values (FR-002)
- rejection_reason: optional, ≤500 chars, settable only through the reject
  operation (FR-007)

### TicketHistory

One immutable audit record for a lifecycle event. Table: `ticket_history`.
**Append-only: no update or delete path exists anywhere in the service layer,
the model has no `updated_at`, and integration tests lock that in (FR-022;
research D2).**

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| id | BIGINT PK | auto | Ordering within a ticket falls back to id when timestamps tie |
| ticket_id | BIGINT FK → tickets.id | not null | Indexed; cascade delete only with its ticket (never exercised — tickets are not deleted) |
| event_type | ENUM `HistoryEventType` | not null | created / approved / rejected / assigned / reassigned / status_changed |
| actor_id | BIGINT FK → users.id | not null | Who performed the action (FR-010/FR-015/FR-021) |
| from_status | ENUM `TicketStatus` | null | Populated for `status_changed`, `approved`, `rejected` |
| to_status | ENUM `TicketStatus` | null | Populated for the same three event types |
| previous_assignee_id | BIGINT FK → users.id | null | Populated for `assigned` (null → member is legal) and `reassigned` |
| new_assignee_id | BIGINT FK → users.id | null | Populated for `assigned` and `reassigned` |
| reason | VARCHAR(500) | null | Populated for `rejected` when a reason was given (FR-007, FR-010) |
| created_at | DATETIME | not null | `server_default=func.now()`; **no `updated_at`** — immutable row |

Indexes: `ticket_id` (+ `created_at, id` composite for chronological reads).

Population matrix (which columns each event fills — everything else stays
NULL):

| event_type | from_status | to_status | previous_assignee_id | new_assignee_id | reason |
|------------|-------------|-----------|----------------------|-----------------|--------|
| `created` | – | ✔ (open or pending_approval) | – | – | – |
| `approved` | ✔ pending_approval | ✔ open | – | – | – |
| `rejected` | ✔ pending_approval | ✔ rejected | – | – | ✔ if given |
| `assigned` | – | – | ✔ (null on first) | ✔ | – |
| `reassigned` | – | – | ✔ | ✔ | – |
| `status_changed` | ✔ | ✔ | – | – | – |

## Ticket State Machine (FR-018 — the authoritative edge list)

```text
                     ┌──────────────── create, needs_approval=false ───────────┐
                     ▼                                                         │
                  ┌──────┐   start work    ┌──────────────┐   pause    ┌─────────┐
  create,         │ OPEN │ ──────────────▶ │ IN_PROGRESS  │ ─────────▶ │ ON_HOLD │
  needs_approval  └──────┘                 └──────────────┘ ◀───────── └─────────┘
  =true                        ▲                │      ▲        resume     │
     │                         │                │      └──── pause/resume┤
     ▼                         │                ▼                        ▼
┌──────────────────┐   approve  │          ┌───────┐   finish        ┌──────┐
│ PENDING_APPROVAL │ ───────────┘          │ DONE  │ ◀── finish ─────│ (any │
│  ┌───────────┐   │ (approver)            └───────┘                 │ work │
│  │ REJECTED  │   │  reject (approver)     TERMINAL                  │ st.) │
│  │ TERMINAL  │   │                                        ┌──────┐ └──────┘
│  └───────────┘   │                                        │ OPEN │◀─(assign
└──────────────────┘   assignment never changes status       └──────┘  does not
                                                              transition)
```

Machine as data (`ticket_state_machine.TRANSITIONS`, research D3):

| From | Legal successors |
|------|------------------|
| `open` | `in_progress` |
| `pending_approval` | `open` (approve), `rejected` (reject) |
| `in_progress` | `on_hold`, `done` |
| `on_hold` | `in_progress`, `done` |
| `done` | — (terminal, FR-020) |
| `rejected` | — (terminal, FR-020) |

Actor rules per transition (FR-019, FR-008, FR-014):

| Transition | Permitted actors |
|------------|------------------|
| `pending_approval → open` / `→ rejected` | Designated approver(s) — Support team leader(s) — **except the ticket's creator** (research D1, D10) |
| `open → in_progress`, `in_progress ↔ on_hold`, `in_progress/on_hold → done` | The ticket's `assigned_to` member, or a Super Admin |
| Assignment (not a status transition) | Super Admin or Support Team Leader (FR-014) |

Assignment/reassignment records an `assigned`/`reassigned` history event but
never changes `status` (spec assumption); it is permitted in workable states
only — `open`, `in_progress`, `on_hold` (FR-012/FR-013).

## Derived / Computed Rules (no extra tables)

- **Designated approver** (research D1): the leaders of the active team named
  "Support" via the existing `team_leaders` junction — configured through
  001's team-leadership management, not new state.
- **Support Team member** (research D6/D7): a user whose `team` is the
  Support team (case-insensitive name match, same convention as
  `skill_profile_service.SUPPORT_TEAM_NAME`) and whose account is active.
- **Visibility** (research D6): Super Admin and Support Team Leader see all
  tickets; everyone else sees tickets they created or are assigned to.
  Detail and history inherit the same rule.
- **Inactive assignee** (spec edge case): if a ticket's assignee becomes
  deactivated or leaves the Support team, the ticket keeps its status; the
  member loses transition rights; Super Admin / Support Team Leader can
  reassign (FR-012). No schema flag needed — the condition is derived by
  comparing against current user state at read time.

## Migration

`backend/alembic/versions/0003_create_tickets.py` (research D8):

- **Up**: create `tickets`, then `ticket_history` (FK to tickets), with all
  FKs to `users`/`categories` and the indexes above.
- **Down**: drop `ticket_history`, then `tickets`. Must upgrade and downgrade
  cleanly (Constitution V gate).
