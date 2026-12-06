# Implementation Plan: Mark All Notifications Read

**Branch**: `develop` | **Date**: 2026-12-06 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/012-mark-all-notifications-read/spec.md`

## Summary

Add a single "Mark all read" action to the existing notifications page that marks every unread notification belonging to the signed-in user as read in one step, with the control disabled when there is nothing to mark (no notifications, or unread count 0). Backend: one new bulk-read endpoint scoped to the authenticated recipient, implemented as a single filtered `UPDATE` in `notification_service`. Frontend: one mutation hook reusing the existing `[NOTIFICATIONS_KEY]` invalidation namespace plus a header-level button on `NotificationsPage`. No schema change — the `is_read` column already exists.

## Technical Context

**Language/Version**: Python 3.12+ (backend), Node 20+/TypeScript strict (frontend)

**Primary Dependencies**: FastAPI, Pydantic v2, SQLAlchemy 2.0 async (backend); React + TanStack Query + openapi-fetch via `src/api/client.ts` (frontend)

**Storage**: MySQL 8 — existing `notifications` table; **no migration needed** (feature changes only the `is_read` flag on existing rows)

**Testing**: pytest + pytest-asyncio (backend unit + ASGITransport integration); vitest (frontend component tests)

**Target Platform**: Web app served at :5173 (dev) / :8080 (Docker); API at `/api/*`

**Project Type**: Web application (FastAPI backend + Vite/React frontend, contract = OpenAPI schema)

**Performance Goals**: Mark-all completes in a single bulk UPDATE — one round trip regardless of row count (spec SC-001: ≤100 unread in <3s, comfortably met)

**Constraints**: Bulk UPDATE must be recipient-scoped (`recipient_id == user.id AND is_read == false`); response and unread-count must stay consistent without N+1 queries

**Scale/Scope**: One endpoint, one service function, one hook, one button on an existing routed page

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Simplicity First | ✅ PASS | One service function (single bulk UPDATE), one endpoint, one hook, one button. No new abstractions or dependencies. |
| II. Type Safety Everywhere | ✅ PASS | New Pydantic v2 response schema; frontend types derive from regenerated `schema.d.ts` via `src/api/client.ts` — no hand-written duplicates. mypy strict + `tsc --noEmit` gates apply. |
| III. Test-First Development | ✅ PASS | Plan includes failing tests first: unit tests for `mark_all_read` service (scope, idempotency, count), integration tests for the endpoint (auth-required, cross-user isolation), component tests for button disabled/enabled states. |
| IV. Clean API Contract | ✅ PASS | New endpoint documented in contracts + regenerated OpenAPI; frontend consumes via typed client only. |
| V. Async by Default | ✅ PASS | Async endpoint, async SQLAlchemy `update()` statement; no schema change ⇒ no migration (gate 3 n/a). |
| VI. Simple, Transparent Data Flow | ✅ PASS | Request (none) → service bulk UPDATE → typed response schema. |
| VII. AI-Assisted Decisions | ✅ N/A | No AI involvement. |
| VIII. Routed, Refresh-Safe Pages | ✅ PASS | No new view — extends the already-routed `/notifications` page; read state persists server-side. |
| IX. Dedicated Create/Edit Flows | ✅ N/A | No entity creation/editing; this is a list-view bulk action, which Principle IX explicitly permits ("list views … bulk actions"). |

**Post-design re-check**: ✅ No violations. Complexity Tracking table stays empty.

## Project Structure

### Documentation (this feature)

```text
specs/012-mark-all-notifications-read/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/
│   └── api.md           # Phase 1 output — new endpoint contract
├── checklists/
│   └── requirements.md  # From /speckit-specify
└── tasks.md             # Phase 2 output (/speckit-tasks — NOT created here)
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── api/notifications.py            # + POST /api/notifications/read-all route
│   ├── schemas/notification.py         # + MarkAllReadOut response schema
│   └── services/notification_service.py # + mark_all_read() bulk update
└── tests/
    ├── unit/test_notification_service.py        # + service tests (mark_all_read)
    └── integration/test_notifications.py        # + endpoint tests (read-all)

frontend/
├── src/
│   ├── api/schema.d.ts                  # regenerated (npm run generate-api)
│   └── features/notifications/
│       ├── hooks.ts                     # + useMarkAllRead mutation
│       ├── NotificationsPage.tsx        # + "Mark all read" header button
│       └── NotificationsPage.test.tsx   # + button state/behavior tests
```

**Structure Decision**: Existing feature-008 layout extended in place — no new modules, no new routes, no migration. Files touched are exactly those that already own notification behavior.

## Complexity Tracking

> No constitution violations — table intentionally empty.
