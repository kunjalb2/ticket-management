# Implementation Plan: Ticket Comment Q&A

**Branch**: `008-ticket-comment-qa` | **Date**: 2026-11-07 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/008-ticket-comment-qa/spec.md`

## Summary

Add an immutable, chronological comment thread to every ticket detail view with a
lightweight Question/Answer framing: any user with ticket view access can post
plain-text comments; an author may flag a comment as a Question, which surfaces an
"Awaiting response" indicator until the expected respondent (ticket creator, or the
assignee when the creator asked) replies. Every comment is appended to the ticket's
audit history. The feature also builds the (previously nonexistent) minimal in-app
notification foundation — per-user notification records, a list view in the app
shell with unread count, mark-as-read — and notifies the other direct participant
on each comment, with a distinguishable notification type for Questions. Team
Leaders and Super Admins are never per-comment notified.

Technical approach: two new SQLAlchemy models (`ticket_comment`, `notification`)
shipped in one Alembic migration (`0006`); a new `comment_service` and
`notification_service` behind thin routers (`/api/tickets/{id}/comments`,
`/api/notifications`); `HistoryEventType` gains a `commented` value; frontend gets
a `CommentThread` section on `TicketDetail`, a `NotificationBell` in the app
header, and a `/notifications` route (Principle VIII).

## Technical Context

**Language/Version**: Python 3.12+ (backend), Node 20+ / TypeScript strict (frontend)

**Primary Dependencies**: FastAPI, Pydantic v2, SQLAlchemy 2.0 async, Alembic;
React 18, Vite, React Router, TanStack Query, Tailwind, openapi-fetch

**Storage**: MySQL 8 (localhost:3306), all schema changes via Alembic

**Testing**: pytest + pytest-asyncio (auto mode); vitest for component tests

**Target Platform**: Web (Vite dev server :5173 proxying `/api` to :8000)

**Project Type**: Web application (backend/ + frontend/)

**Performance Goals**: Comment thread fetch under 300ms p95 at typical thread sizes
(under 200 comments); unread count fetched with shell render without blocking nav

**Constraints**: Comments immutable (no update/delete code paths, FR-009);
comment access strictly a subset of ticket view access (FR-002, reuse
`_can_see_ticket`); comment post must not fail due to notification issues (FR-032)

**Scale/Scope**: ~2 new models, 1 migration, 2 new services, 2 new routers, 6 new
endpoints, 1 new history event type, 4 new frontend components, 1 new route

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-checked after Phase 1 design — PASS.*

| # | Principle | Compliance |
|---|-----------|------------|
| I | Simplicity First | Two flat tables, no threading/reply trees, no per-comment read tracking. Notifications are a single table + 3 endpoints. No new dependencies. Awaiting-response is computed from comment ordering, not stored state. |
| II | Type Safety | New Pydantic schemas (`CommentCreate`, `CommentOut`, `NotificationOut`) in `schemas/`; models fully `Mapped[]`-typed; mypy strict gate; frontend types generated from OpenAPI (`npm run generate-api`) — no hand-written duplicates. |
| III | Test-First (NON-NEGOTIABLE) | `tasks.md` (via /speckit-tasks) will order failing unit tests (`comment_service`, `notification_service`) and integration tests (each new endpoint: happy + error path) before implementation; vitest component tests for CommentThread and NotificationsPage. |
| IV | Clean API Contract | All access via new REST endpoints; routers thin (status codes + delegation); FR-002 enforced inside `comment_service` via the same `_can_see_ticket` visibility predicate — no inline role checks in handlers. |
| V | Async, Scalable | Async endpoints/sessions throughout; no in-process state — notifications persist in MySQL so any worker serves them; comment post + history entry + notifications in one transaction (FR-031 atomicity). FR-032 is satisfied structurally: notifications are written in the same transaction, not "sent" — there is no external delivery channel to fail (in-app only, no email in scope). |
| VI | Simple Data Flow | Request schema → service → SQLAlchemy model → response schema, one readable path per endpoint. |
| VII | AI Decisions | Not applicable — no AI involvement in this feature. |
| VIII | Routed, Refresh-Safe | Notification list is a primary view at `/notifications` (URL-routed, refresh-safe, declared in `routes.tsx`, gated to any authenticated user). Comment thread lives on `/tickets/:id` — already routed; no new primary view needed there. Unread count is shell chrome (badge), not a primary view. Component tests will cover routed identity + refresh behavior for `/notifications` per the constitution's quality gate 6. |
| IX | Dedicated Create/Edit Flows | Comment posting is not entity create/edit in the list-view sense — it is a composer bound to one entity's detail page (same pattern as the existing ticket status/assignment actions on TicketDetail). No inline forms in any list view. |

**Gate result**: PASS — no violations to track in Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/008-ticket-comment-qa/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output
│   └── api.md           # REST contract for comments + notifications
└── tasks.md             # Phase 2 output (/speckit-tasks — NOT created here)
```

### Source Code (repository root)

```text
backend/
├── alembic/versions/
│   └── 0006_ticket_comments_and_notifications.py   # new migration
├── app/
│   ├── api/
│   │   ├── notifications.py                        # new router (list, mark-read, unread count)
│   │   └── tickets.py                              # + comments endpoints (list, post)
│   ├── models/
│   │   ├── ticket_comment.py                       # new model
│   │   ├── notification.py                         # new model
│   │   └── ticket_history.py                       # + "commented" event type
│   ├── schemas/
│   │   ├── comment.py                              # new schemas
│   │   └── notification.py                         # new schemas
│   ├── services/
│   │   ├── comment_service.py                      # new: post/list/visibility/awaiting
│   │   └── notification_service.py                 # new: create/list/mark-read/unread count
│   └── main.py                                     # + notifications router
└── tests/
    ├── unit/
    │   ├── test_comment_service.py                 # new
    │   └── test_notification_service.py            # new
    └── integration/
        ├── test_comments_api.py                    # new
        └── test_notifications_api.py               # new

frontend/
├── src/
│   ├── api/
│   │   ├── schema.d.ts                             # regenerated (npm run generate-api)
│   │   └── client.ts                               # + comment/notification types & paths
│   ├── App.tsx                                     # + NotificationBell in header
│   ├── routes.tsx                                  # + /notifications route
│   ├── components/
│   │   └── NotificationBell.tsx                    # new: unread badge + link to /notifications
│   └── features/
│       ├── tickets/
│       │   ├── CommentThread.tsx                   # new: thread + composer
│       │   ├── CommentThread.test.tsx              # new
│       │   └── hooks.ts                            # + comment query/mutation hooks
│       └── notifications/
│           ├── NotificationsPage.tsx               # new: list, mark-as-read
│           ├── NotificationsPage.test.tsx          # new
│           └── hooks.ts                            # new: TanStack Query hooks
```

**Structure Decision**: Matches the established backend layering (`api/` thin →
`services/` rules → `models/` persistence → `schemas/` contract) and the frontend
domain-scoped `features/` layout. Comments extend the existing tickets domain;
notifications are a new domain.

## Complexity Tracking

> No constitution violations — table intentionally empty.
