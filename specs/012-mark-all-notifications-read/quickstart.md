# Quickstart: Mark All Notifications Read

**Feature**: 012-mark-all-notifications-read | **Date**: 2026-12-06

Validation guide proving the feature works end to end. See [contracts/api.md](./contracts/api.md) for the endpoint contract and [data-model.md](./data-model.md) for what mutates.

## Prerequisites

1. Backend venv installed and migrations applied:
   ```bash
   cd backend
   .venv/bin/pip install -e .
   .venv/bin/alembic upgrade head
   ```
2. MySQL 8 running on localhost:3306 (`root`, no password) — required by the automated tests.
3. An admin bootstrapped (needed to sign in users via the UI):
   ```bash
   cd backend
   INITIAL_ADMIN_NAME="System Admin" INITIAL_ADMIN_EMAIL=admin@ticket.local \
   INITIAL_ADMIN_PASSWORD=change-me-please .venv/bin/python scripts/create_initial_admin.py
   ```
4. Backend running: `.venv/bin/python -m uvicorn app.main:app --reload --port 8000`, frontend running: `cd frontend && npm run dev`.

## Automated validation (write these tests FIRST — constitution Principle III)

```bash
cd backend && .venv/bin/python -m pytest tests/unit/test_notification_service.py tests/integration/test_notifications.py
cd frontend && npm run test
```

Expected coverage before implementation (these are the failing-first tests):

| Layer | Proves |
|-------|--------|
| Backend unit (`notification_service.mark_all_read`) | Only the acting user's unread rows flip; already-read rows untouched; `marked_count` is accurate; second call returns `marked_count: 0` (idempotency, FR-008). |
| Backend integration (`POST /api/notifications/read-all`) | 200 + `{marked_count: N, unread_count: 0}`; `401` without a session (FR-010); user B's notifications unaffected by user A's call (FR-002); response schema matches contracts/api.md. |
| Frontend component (`NotificationsPage.test.tsx`) | Button visible and disabled with zero notifications (FR-003); disabled when unread count is 0 (FR-004); enabled with ≥1 unread (FR-005); click marks all read and the unread indicator clears without reload (FR-006). |

After implementation, the type gates must pass:

```bash
cd backend && .venv/bin/python -m mypy app
cd frontend && npx tsc --noEmit
```

⚠️ After any backend endpoint change: restart the backend, then `cd frontend && npm run generate-api` (regenerates `src/api/schema.d.ts`).

## Manual end-to-end walk

1. Sign in as user A (a ticket participant) and user B in separate browser profiles.
2. As user B, comment on tickets raised by user A so A accumulates several unread notifications. Confirm A's header bell shows a non-zero badge.
3. As user A, open `http://localhost:5173/notifications`:
   - Rows show the "Unread" pill; **"Mark all read" is enabled** (FR-005).
4. Click **Mark all read** once:
   - All rows lose the unread pill; page unread count and header bell badge go to 0 **without a page reload** (FR-001, FR-006, SC-002).
   - The button becomes **disabled** (FR-004).
5. Refresh the page (F5) — everything still read, count still 0 (FR-007, Principle VIII refresh-safety).
6. Cross-user isolation: sign in as user B — B's own unread count is **unchanged** by step 4 (FR-002, US-3).
7. Edge cases to spot-check:
   - **Empty state**: as a brand-new user with no notifications, the page shows the empty state and the button is visible but disabled (FR-003).
   - **Double click**: during the in-flight request the button cannot re-fire (loading state); after success a further click is impossible (disabled) (FR-008).
   - **Late arrivals**: with the page open, generate a new notification as B, then click Mark all read — the fresh notification is also cleared (bulk matches current unread, not page-load snapshot).
   - **Failure path**: stop the backend, click the (enabled) button → error toast appears, rows stay unread, count stays accurate; restart the backend, click again → succeeds (FR-009).

## Success criteria mapping

| Spec criterion | Verified by |
|----------------|-------------|
| SC-001 (any N in one action, <3s) | Single-request contract + manual walk step 4 with many unread |
| SC-002 (count 0 everywhere, no reload) | Step 4 + integration `unread_count: 0` assertion |
| SC-003 (disabled/enabled matrix) | Component tests + manual steps 3, 4 (end), 7 (empty) |
| SC-004 (failure leaves state accurate) | Step 7 failure path + absence of optimistic zeroing in tests |
| SC-005 (1 action for any N) | `marked_count` assertions in unit/integration tests |
