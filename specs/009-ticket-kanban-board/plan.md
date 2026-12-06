# Implementation Plan: Ticket Kanban Board

**Branch**: `009-ticket-kanban-board` | **Date**: 2026-11-07 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/009-ticket-kanban-board/spec.md`

## Summary

Add a routed `/tickets/board` Kanban view. Support Team members get a
drag-and-drop board of tickets **assigned to them** (columns: open,
in_progress, on_hold, done); other Members get a **read-only** board of
tickets **they raised** across all six statuses. Dragging a card calls the
existing `POST /api/tickets/{id}/status` action (state machine, permissions,
and history enforcement unchanged), with optimistic move + revert-on-failure.
Two backend deltas emerge from research: (1) the status-change request gains
an optional `source` field so history can note "changed via board", and
(2) status changes now notify the other ticket participant — a flow the spec
assumed but the codebase does not yet have (feature 008 added only comment
notifications), so it is introduced here and applies identically to manual
changes.

## Technical Context

**Language/Version**: Python 3.12+ (backend), TypeScript 5.5 strict / React 18 (frontend), Node 20+

**Primary Dependencies**: FastAPI + Pydantic v2 + SQLAlchemy 2.0 async (backend); React Router 7, TanStack Query 5, openapi-fetch, Tailwind (frontend); **new: `@dnd-kit/core`** (drag-and-drop — research D1)

**Storage**: MySQL 8, Alembic migrations (one new migration: `0007` extends the native `notifications.type` enum with `status_changed` — research D5)

**Testing**: pytest + pytest-asyncio (unit: services; integration: httpx ASGITransport); vitest + Testing Library (frontend component tests)

**Target Platform**: Web (Vite dev server :5173 proxying /api to :8000)

**Project Type**: Web application (backend `backend/`, frontend `frontend/`)

**Performance Goals**: Board renders ≤100 assigned/raised tickets within 2s of navigation (spec SC-005); one batched comments query for the awaiting-response indicator — never N+1 (research D3)

**Constraints**: No new permission path — the board reuses `ticket_service.change_status` verbatim; every invalid drop reverts via the existing 409/403 responses (spec FR-008/FR-014)

**Scale/Scope**: One new frontend route + page, one new backend migration, two additive OpenAPI changes; Team Leader / Super Admin boards explicitly deferred (spec FR-006)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|---|---|---|
| I. Simplicity First | ✅ Pass | Reuses `GET /api/tickets` (no new board endpoint, research D2) and `change_status` (no parallel action path). New dependency `@dnd-kit/core` is user-mandated and justified by built-in keyboard accessibility; `@dnd-kit/sortable` is deliberately **not** added — intra-column order is not persisted, so sortable's reorder machinery would be speculative (research D1). |
| II. Type Safety Everywhere | ✅ Pass | All contract changes flow through Pydantic schemas → OpenAPI → `npm run generate-api`; frontend imports generated types only. mypy strict and `tsc --noEmit` are gates. The frontend drag-affordance map (research D6) is a typed constant covering UX affordances only — the server remains the sole enforcement point. |
| III. Test-First (NON-NEGOTIABLE) | ✅ Pass | Backend: unit tests for status-change notifications + `source` detail persistence; integration tests for the additive contract changes. Frontend: component tests for board rendering per role, drag→mutation→revert-on-error, read-only mode, routed view identity + refresh (gate 6). |
| IV. Clean API Contract | ✅ Pass | Both changes are **additive** (optional `source` request field; `awaiting_response` now populated on list payloads; new `status_changed` notification type). No breaking change; flagged in review per gate 4. OpenAPI regenerated after implementation. |
| V. Async by Default | ✅ Pass | All new backend code is async; the schema change ships as Alembic migration `0007` with upgrade/downgrade (native MySQL enum ALTER). |
| VI. Simple, Transparent Data Flow | ✅ Pass | Notification write happens inside `change_status`'s existing locked transaction (same shape as 008's comment flow) — single readable path, no new layer. |
| VII. AI-Assisted Decisions | ✅ N/A | No AI involvement. |
| VIII. Routed, Refresh-Safe Pages | ✅ Pass | `/tickets/board` is a primary view in `routes.tsx` guarded by `<RequireRole roles={["team_member"]}>` (Team Leader/Super Admin excluded per spec FR-006); view identity lives in the URL; component test covers refresh identity. |
| IX. Dedicated Create/Edit Flows | ✅ Pass | The board is a browse/act view; no data-entry forms are added. |

**Post-design re-check**: still pass — see Complexity Tracking for the one
justified deviation (net-new status-change notifications, which the spec's
dependency list assumed to exist).

## Project Structure

### Documentation (this feature)

```text
specs/009-ticket-kanban-board/
├── plan.md              # This file
├── research.md          # Phase 0 output — decisions D1..D7
├── data-model.md        # Phase 1 output — entities, migration 0007, column model
├── quickstart.md        # Phase 1 output — end-to-end validation walkthrough
├── contracts/
│   └── api.md           # Phase 1 output — additive OpenAPI contract deltas
└── tasks.md             # Phase 2 output (/speckit-tasks) — NOT created here
```

### Source Code (repository root)

```text
backend/
├── alembic/versions/
│   └── 0007_notification_status_changed_type.py   # extends notifications.type enum
├── app/
│   ├── models/notification.py                     # NotificationType gains status_changed
│   ├── schemas/ticket.py                          # StatusChangeRequest.source; StatusChangeDetail
│   ├── services/
│   │   ├── notification_service.py                # create_for_status_change (D5)
│   │   ├── ticket_service.py                      # change_status: source detail + notification in-transaction
│   │   └── comment_service.py                     # batched awaiting-response helper for lists (D3)
│   └── api/tickets.py                             # list endpoint populates awaiting_response; status endpoint passes source
└── tests/
    ├── unit/test_notification_service.py          # status-change recipient/message rules
    ├── unit/test_ticket_service_status.py         # source detail + notification in change_status
    └── integration/test_tickets_board_contract.py # additive contract paths (list awaiting_response, source accepted, notification created)

frontend/
├── package.json                                   # + @dnd-kit/core
├── src/
│   ├── routes.tsx                                 # /tickets/board route (team_member only)
│   ├── components/AppNav (shell)                  # "Board" nav entry for team_member
│   ├── api/client.ts                              # regenerated schema.d.ts derived types (no hand-written types)
│   └── features/tickets/
│       ├── board/                                 # NEW domain folder (co-located tests per repo pattern)
│       │   ├── TicketBoardPage.tsx                # routed page: picks support/member variant, loads data
│       │   ├── BoardColumn.tsx                    # droppable column (count, empty state, drop affordance)
│       │   ├── TicketCard.tsx                     # draggable card (design-system Badge, question indicator)
│       │   ├── boardRules.ts                      # typed transition map for drag affordances (D6)
│       │   ├── useBoardTickets.ts                 # TanStack Query load + optimistic onMutate/rollback (D7)
│       │   └── TicketBoardPage.test.tsx           # role rendering, drag→revert, read-only, refresh identity
│       └── hooks.ts                               # useChangeStatus gains optional source; list hook unchanged shape
└── (npm run generate-api refreshes src/api/schema.d.ts after backend restart)
```

**Structure Decision**: Existing two-project layout (`backend/` + `frontend/`)
with the board as a new `features/tickets/board/` domain folder following the
repo's co-located-test convention. No new top-level modules.

## Complexity Tracking

> One deviation from the spec's assumptions, justified:

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| Spec assumed "the status-change notification flow already defined in 005" exists; it does not (008 delivered only comment notifications) | Spec FR-012 requires creator notification on every status change "identically regardless of how the change was made" | Skipping notifications would violate the spec's success criterion SC-003; adding board-only notifications would violate FR-012's parity requirement and create a second, divergent flow. Net-new implementation in `notification_service` + migration `0007` is the minimal honest path. |
