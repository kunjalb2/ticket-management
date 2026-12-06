# Implementation Plan: Ticket Lifecycle

**Branch**: `003-ticket-lifecycle` | **Date**: 2026-10-30 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/003-ticket-lifecycle/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Build the core ticket lifecycle: any signed-in staff member raises a ticket
(category + description + priority); the category's "Needs Approval" flag
routes it either straight to OPEN or into PENDING_APPROVAL for the designated
approver — the leader(s) of the Support team — who approves (→ OPEN) or
rejects with an optional reason (→ REJECTED, terminal, reason visible to the
creator). Super Admins and the Support Team Leader manually assign/reassign
tickets to active Support Team members through a single `assign` service
operation that the future AI-selection spec can replace the *selection* step
of (recommendations advisory only, Constitution VII). Assigned members walk
the ticket through an explicit seven-transition state machine
(PENDING_APPROVAL → OPEN/REJECTED, OPEN → IN_PROGRESS, IN_PROGRESS ↔ ON_HOLD,
IN_PROGRESS/ON_HOLD → DONE) with every illegal transition refused. Every
lifecycle event appends an immutable history entry (event, actor, timestamp,
event-specific details) that no one — not even Super Admin — can edit or
delete. Technical approach: two new tables (`tickets`, `ticket_history`) in
Alembic migration `0003`, native MySQL enums for status/priority/event type,
one service module owning the state machine and append-only history writes,
row locking (`FOR UPDATE`) on mutations for concurrent-action safety, and a
FastAPI router + React `features/tickets` module reusing 001/002's auth,
role-gate, and TanStack Query conventions wholesale.

## Technical Context

**Language/Version**: Python 3.12 (backend), TypeScript 5.x on Node 20+ (frontend) — unchanged from 001/002

**Primary Dependencies**: FastAPI, Pydantic v2, SQLAlchemy 2.0 (async), Alembic, asyncmy, React 18, Vite, Tailwind CSS, TanStack Query v5, openapi-typescript + openapi-fetch — all already in the project; **no new dependencies**

**Storage**: MySQL 8 (via SQLAlchemy 2.0 async + Alembic migration `0003`)

**Testing**: pytest + pytest-asyncio (backend: unit tests for the state machine + service rules, API integration tests per endpoint including the role matrix); Vitest + React Testing Library (frontend)

**Target Platform**: Web (browsers, evergreen); stateless ASGI backend

**Performance Goals**: Ticket create/read/history respond in under 1s perceived; the pending-approval queue loads the approver's working set in one request; the SC-001/SC-002 demonstration journeys (reject path, assign → IN_PROGRESS → ON_HOLD → DONE path) each complete in a single interactive session

**Constraints**: History is append-only — no UPDATE/DELETE code path may exist for `ticket_history` (FR-022, Constitution-level non-negotiable in spec); every status change validated against the explicit transition table in FR-018 — no transition may bypass it; mutations on a ticket take a row lock so exactly one of two conflicting concurrent actions wins (spec edge case); REJECTED and DONE are terminal (FR-009, FR-020); a creator can never approve their own ticket (FR-008)

**Scale/Scope**: Internal org tool: hundreds to low thousands of tickets. Surface: 8 API endpoints, 2 tables, 1 migration, 2 models, 1 service module (+ state machine), ~3 frontend views (create/list, approvals queue, ticket detail with history + actions).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | Gate Question | Status |
|---|-----------|---------------|--------|
| I | Simplicity First | Is every layer/dependency justified by a current requirement? | PASS — two tables, one service module, one router, one frontend feature folder; approver designation reuses the existing `team_leaders` junction on the "Support" team instead of a new config table (research D1); no repository pattern, no event bus, no new dependency. |
| II | Type Safety Everywhere | Pydantic v2 schemas + typed SQLAlchemy model + strict mypy/TS; single type source of truth? | PASS — `TicketCreate/TicketOut/TicketHistoryOut/StatusChange/AssignRequest/RejectRequest` Pydantic v2; `TicketStatus`/`TicketPriority`/`HistoryEventType` as typed enums shared by model and schemas; frontend types regenerated from OpenAPI. |
| III | Test-First | Failing-test-first for every FR; integration tests happy + error path per endpoint? | PASS — unit tests cover every state-machine transition and refusal plus service rules (terminal states, self-approval ban, inactive-assignee handling); API integration tests per endpoint incl. role matrix and the SC-001/SC-002 end-to-end journeys. |
| IV | Clean API Contract | Frontend talks only through the HTTP API; OpenAPI in sync? | PASS — contracts/api.md defines 8 endpoints; no direct DB access; no internal detail (state-machine representation, locking) leaks through responses. |
| V | Async & Scalable | All I/O async; schema change via Alembic; no in-process state? | PASS — async endpoints/sessions; migration `0003` upgrades and downgrades cleanly; the transition table is a constant (immutable, process-safe), all state in MySQL. |
| VI | Transparent Data Flow | Single readable path? | PASS — router → `ticket_service` function (+ `ticket_state_machine` constant) → `Ticket`/`TicketHistory` models → Pydantic schema; same shape as `category_service`/`team_service`. |
| VII | AI-Assisted Decisions | AI-generated recommendations involved? | N/A in this feature — assignment is fully manual (spec FR-016). The assignment step is a single self-contained service operation so the future AI spec can only inject a *suggested* assignee; the human confirm step and history record stay mandatory. Design keeps that seam open without building any AI code now. |

**Post-design re-check (Phase 1)**: PASS — data-model.md and contracts/api.md
add no violations. Every endpoint declares its required role; history
endpoints enforce ticket visibility (FR-024/FR-026) rather than exposing all
tickets to everyone; the state machine lives in one constant module with no
side channel for transitions.

## Project Structure

### Documentation (this feature)

```text
specs/003-ticket-lifecycle/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md        # Phase 1 output (/speckit-plan command)
├── quickstart.md        # Phase 1 output (/speckit-plan command)
├── contracts/           # Phase 1 output (/speckit-plan command)
│   └── api.md           # HTTP API contract (endpoint-level, role-gated)
├── checklists/
│   └── requirements.md  # Spec quality checklist (/speckit-specify output)
└── tasks.md             # Phase 2 output (/speckit-tasks command - NOT created by /speckit-plan)
```

### Source Code (repository root)

```text
backend/
├── alembic/
│   └── versions/
│       └── 0003_create_tickets.py       # NEW: tickets + ticket_history (up + down)
├── app/
│   ├── api/
│   │   └── tickets.py                   # NEW: 8 endpoints, role-declared via require_role
│   ├── models/
│   │   ├── ticket.py                    # NEW: Ticket model (TicketStatus, TicketPriority)
│   │   └── ticket_history.py            # NEW: TicketHistory model (HistoryEventType)
│   ├── schemas/
│   │   └── ticket.py                    # NEW: TicketCreate / TicketOut / TicketHistoryOut /
│   │                                    #      RejectRequest / AssignRequest / StatusChangeRequest
│   ├── services/
│   │   ├── ticket_state_machine.py      # NEW: TRANSITIONS constant + validate/next-status helpers
│   │   └── ticket_service.py            # NEW: create / approve / reject / assign / change_status /
│   │                                    #      list / get / history — append-only history writes,
│   │                                    #      FOR UPDATE row locks, visibility rules
│   └── main.py                          # EDIT: register tickets router
└── tests/
    ├── unit/
    │   ├── test_ticket_state_machine.py # NEW: every legal transition + every refusal
    │   └── test_ticket_service.py       # NEW: terminal states, self-approval ban, assignability,
    │                                    #      append-only history shape, inactive-assignee rules
    └── integration/
        ├── test_tickets.py              # NEW: happy + error path per endpoint, SC-001/SC-002 journeys
        └── test_ticket_role_matrix.py   # NEW: create/approve/reject/assign/status × all roles

frontend/src/features/tickets/          # NEW: ticket list + create form, approvals queue,
│                                       #   ticket detail (history timeline, assign/status actions)
└── ...                                 # App routing/nav wired to the new feature
```

**Structure Decision**: Mirrors 001/002 exactly — `app/api` router →
`app/services` logic → `app/models` persistence → `app/schemas` Pydantic
edges, tests mirroring source layout under `tests/unit` and
`tests/integration`, one Alembic migration per feature, one frontend feature
folder per domain. No new top-level structure is introduced.

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

No violations — the table stays empty.
