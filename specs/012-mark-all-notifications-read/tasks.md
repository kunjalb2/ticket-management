---
description: "Task list for feature 012 — Mark All Notifications Read"
---

# Tasks: Mark All Notifications Read

**Input**: Design documents from `/specs/012-mark-all-notifications-read/`

**Prerequisites**: plan.md ✅, spec.md ✅, research.md ✅, data-model.md ✅, contracts/api.md ✅, quickstart.md ✅

**Tests**: INCLUDED — Constitution Principle III (Test-First Development) is NON-NEGOTIABLE: every behavior ships failing-test-first. Each story phase begins with test tasks that must FAIL for the right reason before implementation begins.

**Organization**: Tasks are grouped by user story (US1 bulk action → US2 button state matrix → US3 personal scope), matching spec.md priorities P1–P3.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

Web app layout per plan.md: `backend/app/` + `backend/tests/`, `frontend/src/` + co-located `frontend/src/features/notifications/*.test.tsx`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Establish a green baseline. This feature adds no project structure, dependencies, or migrations (research D10) — only a baseline check is needed.

- [X] T001 Establish green baseline: run `cd backend && .venv/bin/python -m pytest` and `cd frontend && npm run test`; record results. Expected: only the 9 known pre-existing AI-assignment failures (greenlet/MissingGreenlet) and the flaky `TicketBoardPage.test.tsx` same-column-drop test; everything else green. If anything else fails, stop and fix the environment before proceeding.

**Checkpoint**: Baseline recorded. No migration, no new dependencies, no schema work exists (data-model.md: "Schema changes: None").

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: None required for this feature — the notifications table, auth dependency (`get_current_user`), router, query hooks, `Button` primitive, and `ToastProvider` all already exist from features 006/008/009. No tasks; user story work may begin immediately after Phase 1.

---

## Phase 3: User Story 1 — Bulk-mark all notifications as read (Priority: P1) 🎯 MVP

**Goal**: One "Mark all read" action marks every unread notification of the signed-in user as read in a single request (spec US1, FR-001/002/006/007/008/009/010/011; contracts/api.md).

**Independent Test**: Sign in as a user with several unread notifications, invoke the action once → all rows become read, unread count 0 on page and header bell, state persists across refresh, other users untouched.

### Tests for User Story 1 ⚠️ (write FIRST, verify they FAIL before implementation)

- [X] T002 [P] [US1] Write failing unit tests for `notification_service.mark_all_read` in `backend/tests/unit/test_notification_service.py`: (a) flips all unread rows of the acting user to `is_read=True`; (b) leaves already-read rows untouched; (c) returns accurate marked count; (d) second call returns 0 and changes nothing (idempotency, FR-008); (e) never touches another user's rows (FR-002). Run and confirm failure: function does not exist yet.
- [X] T003 [P] [US1] Write failing integration tests for `POST /api/notifications/read-all` in `backend/tests/integration/test_notifications_api.py` per `specs/012-mark-all-notifications-read/contracts/api.md`: (a) authenticated user with 3 unread → `200` with `{"marked_count": 3, "unread_count": 0}` (exact response schema, no extra fields); (b) `401` without a session cookie (FR-010); (c) `GET /api/notifications` after the call shows all `is_read: true` and `unread_count: 0` (FR-006/007 server side); (d) repeated call → `200` with `{"marked_count": 0, "unread_count": 0}`. Run and confirm failure: 404 route not found.
- [X] T004 [P] [US1] Write failing component tests in `frontend/src/features/notifications/NotificationsPage.test.tsx`: (a) page renders a "Mark all read" button; (b) clicking it calls the bulk endpoint and, on success, all rows render read and the unread count clears without page reload (assert query invalidation, FR-006); (c) on endpoint failure an error toast appears and rows remain unread (FR-009). Run and confirm failure: button not present.

### Implementation for User Story 1

- [X] T005 [US1] Add `MarkAllReadOut(BaseModel)` response schema with fields `marked_count: int` and `unread_count: int` (exact contract in contracts/api.md) to `backend/app/schemas/notification.py`.
- [X] T006 [US1] Implement `mark_all_read(db, user) -> int` in `backend/app/services/notification_service.py` per research D3: single Core-style `update(Notification)` statement with `WHERE recipient_id == user.id AND is_read == False`, executed and committed in one transaction, returning the affected row count. No ORM row loading, no selectinload, no per-row loop.
- [X] T007 [US1] Add `POST /api/notifications/read-all` route to `backend/app/api/notifications.py` (declared above the existing per-item route for clarity, research D2): deps `get_db_session` + `get_current_user` only — no `require_role` (research D9); returns `MarkAllReadOut(marked_count=<service result>, unread_count=0)`.
- [X] T008 [US1] Sync the contract: restart the backend, then run `cd frontend && npm run generate-api` to regenerate `frontend/src/api/schema.d.ts` (constitution gate 4). Confirm the new operation appears in the generated types before touching frontend code.
- [X] T009 [US1] Add `useMarkAllRead` mutation hook to `frontend/src/features/notifications/hooks.ts` per research D5: `api.POST("/api/notifications/read-all")` via the typed client, `onSuccess: invalidateQueries({ queryKey: [NOTIFICATIONS_KEY] })` (updates list + unread-count + header bell together), no optimistic writes, errors thrown for the caller.
- [X] T010 [US1] Render a functional "Mark all read" `Button` (from `components/ui/Button`) in the header row beside the `h1` on `frontend/src/features/notifications/NotificationsPage.tsx` (always rendered, outside the list/`EmptyState` branches — research D6): wire `onClick` to `useMarkAllRead`, `loading`/disabled while the mutation is pending (prevents double-fire, spec edge case), and surface failure via `useToast` from `ToastProvider` (research D7).
- [X] T011 [US1] Run `cd backend && .venv/bin/python -m pytest tests/unit/test_notification_service.py tests/integration/test_notifications_api.py` and `cd frontend && npm run test -- NotificationsPage` — all T002–T004 tests now pass; fix until green.

**Checkpoint**: MVP complete — a user with many unread notifications can clear them all with one click. Backend behavior fully verified; button functional. US2/US3 not yet done (button may lack the disabled matrix).

---

## Phase 4: User Story 2 — Control availability reflects notification state (Priority: P2)

**Goal**: The "Mark all read" button is disabled when there is nothing to mark — no notifications at all, or unread count 0 — and enabled whenever ≥1 unread exists (spec US2, FR-003/004/005).

**Independent Test**: Observe the page in three states — no notifications (visible, disabled), only read notifications (disabled), ≥1 unread (enabled) — plus post-mark-all (disabled).

### Tests for User Story 2 ⚠️ (write FIRST, verify they FAIL)

- [X] T012 [P] [US2] Write failing component tests in `frontend/src/features/notifications/NotificationsPage.test.tsx` covering the full state matrix (SC-003): (a) empty list (no notifications) → button visible but `disabled` (FR-003); (b) all notifications read → `disabled` (FR-004); (c) ≥1 unread → enabled (FR-005); (d) after a successful mark-all the button transitions to `disabled` without reload (US1 scenario 4). Assert visibility separately from disabled state — visibility is the FR-003 trap.

### Implementation for User Story 2

- [X] T013 [US2] Apply the disabled expression `items.length === 0 || unread_count === 0` to the header "Mark all read" button on `frontend/src/features/notifications/NotificationsPage.tsx` (data already present on the `useNotifications` payload; no new query needed). This replaces T010's pending-only disabled logic (pending-disable composes: `disabled={... || markAll.isPending}`).
- [X] T014 [US2] Run `cd frontend && npm run test -- NotificationsPage` — all T012 tests pass; also confirm T004 tests still pass (no regression in US1 behavior).

**Checkpoint**: US1 + US2 both functional — bulk action works and the button never invites a no-op.

---

## Phase 5: User Story 3 — Strictly personal scope (Priority: P3)

**Goal**: Prove the action touches only the acting user's notifications and requires an authenticated session (spec US3, FR-002/010). The implementation (recipient-scoped UPDATE from T006, session dependency from T007) already delivers this; this phase is the test-first proof.

**Independent Test**: Two users each with unread notifications; user A marks all → user B's unread count unchanged; signed-out request rejected.

### Tests for User Story 3 ⚠️ (write FIRST, verify they FAIL)

- [X] T015 [P] [US3] Write failing cross-user integration tests in `backend/tests/integration/test_notifications_api.py`: (a) seed unread notifications for users A and B (participant rule via `notification_service` fixtures); A calls `POST /api/notifications/read-all` → A's rows read, `GET /api/notifications` as B still returns B's original unread count and `is_read: false` rows (FR-002, US3 scenario 1); (b) request with no valid session → `401` and **no** notification row mutated (verify via DB count of `is_read=true` before/after — FR-010, US3 scenario 2); (c) read state produced by bulk equals per-item `POST /{id}/read` state: same rows, same `unread_count` (FR-011).

### Implementation for User Story 3

- [X] T016 [US3] Verify the `recipient_id` filter in `mark_all_read` (`backend/app/services/notification_service.py`) satisfies T015; adjust only if a test fails. No new authorization code expected — the filter IS the boundary (research D9). Run `cd backend && .venv/bin/python -m pytest tests/integration/test_notifications_api.py` until green.

**Checkpoint**: All three user stories independently verified. Feature complete.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Quality gates (constitution workflow gates 1–6) and documentation.

- [X] T017 Run full backend gates: `cd backend && .venv/bin/python -m mypy app` (strict, clean — gate 2) and `cd backend && .venv/bin/python -m pytest` (full suite; only known pre-existing failures allowed).
- [X] T018 [P] Run full frontend gates: `cd frontend && npx tsc --noEmit` (strict, clean — gate 2) and `cd frontend && npm run test` (only the known flaky board test may fail/retry).
- [X] T019 [P] Update documentation: add a one-line mention of "Mark all read" (`POST /api/notifications/read-all`, bulk-read) to the feature-008 section of the root `CLAUDE.md`.
- [ ] T020 Run the manual end-to-end walk in `specs/012-mark-all-notifications-read/quickstart.md` (requires backend on :8000 + frontend on :5173 + bootstrapped admin) and tick off every scenario, including the failure-path spot-check.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: none — start immediately.
- **Foundational (Phase 2)**: empty — no blocking prerequisites.
- **US1 (Phase 3)**: depends only on T001 baseline. This is the MVP path.
- **US2 (Phase 4)**: depends on US1's button existing (T010) — it styles/conditions the same element. Not parallelizable with US3.
- **US3 (Phase 5)**: depends on T006/T007 (the scope and auth being implemented); its tests may be written in parallel with US2 but verified after US1. Semantically independent of US2.
- **Polish (Phase 6)**: depends on all stories complete.

### User Story Dependencies

- **US1 (P1)**: no story dependencies — full backend + frontend vertical slice.
- **US2 (P2)**: refines US1's button (same file, sequential after T010).
- **US3 (P3)**: verification-only phase over US1's implementation; no coupling to US2.

### Within Each User Story

- Tests first, confirmed failing → schema → service → endpoint → contract regen → hook → UI → green.
- Backend before frontend within US1 (T008's regenerated types gate T009/T010).

### Parallel Opportunities

- T002 + T003 + T004 (US1 tests, three different files) — launch together.
- T012 (US2 tests) and T015 (US3 tests) touch different concerns; T015 can be written while T013 is in flight (different files: backend vs frontend) — only their *verification* is ordered.
- T017/T018/T019 in Polish: T018 and T019 parallelizable with each other; T017 separate toolchain.

---

## Parallel Example: User Story 1

```text
# Launch all three failing-test tasks together:
Task: "T002 [P] [US1] unit tests for mark_all_read in backend/tests/unit/test_notification_service.py"
Task: "T003 [P] [US1] integration tests for POST /api/notifications/read-all in backend/tests/integration/test_notifications_api.py"
Task: "T004 [P] [US1] component tests for Mark-all button in frontend/src/features/notifications/NotificationsPage.test.tsx"

# Then implement sequentially (schema → service → endpoint → types → hook → UI):
T005 → T006 → T007 → T008 → T009 → T010
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. T001 baseline
2. T002–T004 failing tests (parallel)
3. T005–T010 implementation (sequential, backend → contract sync → frontend)
4. T011 green — **STOP and VALIDATE**: click the button on `/notifications` with several unread notifications; all clear, count 0, refresh-safe.
5. Ship-ready MVP even before US2/US3 (US2 is a UX guard, US3 is proof of a guarantee US1 already implements).

### Incremental Delivery

1. MVP (US1) → validate
2. US2 disabled matrix → validate all four states
3. US3 cross-user proof → validate isolation
4. Polish gates + quickstart walk → done

## Notes

- No Alembic migration exists in this feature — do not create one (data-model.md).
- No `require_role` on the new endpoint — every authenticated user owns notifications (research D9).
- After any endpoint change: restart backend, then `npm run generate-api` — never hand-edit `schema.d.ts` (constitution gate 4).
- Commit after each task or logical group; verify tests fail for the right reason before implementing.
