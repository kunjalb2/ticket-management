# Quickstart: Ticket Comment Q&A — End-to-End Validation

**Feature**: `008-ticket-comment-qa` | **Date**: 2026-11-07

Runnable validation scenarios proving the feature works end-to-end, mapped to
the specification's Success Criteria (SC-001…SC-007). Endpoint/request shapes
are defined in [contracts/api.md](./contracts/api.md); entity rules in
[data-model.md](./data-model.md).

---

## Prerequisites

1. MySQL 8 on localhost:3306 (`root`, no password).
2. Database migrated:
   ```bash
   cd backend && .venv/Scripts/alembic upgrade head   # applies 0006_ticket_comments_and_notifications
   ```
   Downgrade check (quality gate 3): `alembic downgrade 0005` then
   `alembic upgrade head` — both clean.
3. Users provisioned (same fixtures as feature 007's quickstart):
   - Super Admin (`admin@ticket.local`)
   - Support Team Leader (leads the Support team)
   - Support Member 1 (member of the Support team)
   - Dev Team Leader (leads the Development team)
   - Dev Member (member of the Development team) — will be the ticket creator
4. A ticket exists: created by **Dev Member**, assigned to **Support Member 1**
   (any status; `open` is typical).
5. Backend running on :8000 and frontend on :5173.

---

## Automated Test Verification

```bash
# Backend suite — includes new tests/unit/test_comment_service.py,
# tests/unit/test_notification_service.py, tests/integration/test_comments_api.py,
# tests/integration/test_notifications_api.py
cd backend && .venv/Scripts/python -m pytest

# Backend strict type gate
cd backend && .venv/Scripts/python -m mypy app

# Frontend component tests — includes CommentThread.test.tsx,
# NotificationsPage.test.tsx (routed identity + refresh per gate 6)
cd frontend && npm run test

# Frontend strict type gate (after npm run generate-api)
cd frontend && npx tsc --noEmit
```

Note: 9 pre-existing AI-rig `MissingGreenlet` failures are a known baseline on
this machine and unrelated to this feature.

---

## Scenario 1: Support member asks a Question; creator answers (SC-001, SC-002, SC-005)

1. Sign in as **Support Member 1**; open the assigned ticket (`/tickets/:id`).
2. In the comment composer below the History section, type a clarifying
   question, toggle **Mark as question**, submit.
   - Expected: toast "Comment added"; the comment appears at the end of the
     thread with a Question badge, "Rahul Verma (Support)" attribution, and
     timestamp; the ticket header shows an **Awaiting response** indicator.
   - Verify via API: `POST`/`GET /api/tickets/{id}/comments`; ticket detail now
     has `"awaiting_response": true`.
3. Verify audit: the ticket History section lists a `commented` entry attributed
   to Support Member 1 (SC-006).
4. Sign in as **Dev Member** (ticket creator); open the same ticket.
   - Expected: the flagged Question is visible; badge bell shows an unread
     notification of type `question` ("New question on your ticket #16").
5. As Dev Member, post a plain (unflagged) comment answering it.
   - Expected: awaiting-response indicator clears (`"awaiting_response": false`);
     Support Member 1's bell gains a `comment` notification; Dev Member has **no
     self-notification** (SC-004).

## Scenario 2: Leader/Admin read visibility without noise (SC-003, SC-007)

1. Sign in as **Dev Team Leader** (never posts); open the ticket.
   - Expected: full thread readable, Question badge + awaiting state rendered;
     bell shows **no** notifications from either comment (FR-021).
2. As Dev Team Leader, post a comment.
   - Expected: accepted (no read-only tier, FR-001); Dev Member is notified
     (participant rule); the leader's comment does **not** clear the awaiting
     indicator — only the expected respondent's reply does (research D1).
3. Sign in as **Super Admin**; open any ticket — full thread readable, same rules.
4. Negative access check (SC-007): as a user with no view access (e.g. Dev
   Member on a ticket created by a different team's member who is unassigned and
   not led by Dev Team Leader), request
   `GET /api/tickets/{other_id}/comments` → **403**; `POST` → **403**.
   Unknown ticket id → **404**.

## Scenario 3: Notification lifecycle (SC-004)

1. As a notified user, open `/notifications` (bell link).
   - Expected: list most-recent-first; unread rows visually distinct; each row
     deep-links to `/tickets/:id`.
2. Click **Mark as read** on one row — unread badge count decreases; refresh
   keeps the state (URL-routed view, Principle VIII).
3. `GET /api/notifications/unread-count` reflects the remaining count.

## Scenario 4: Validation and immutability (FR-007/FR-008/FR-009)

1. `POST` a whitespace-only body → **422**; body of 5001 chars → **422**; no
   comment row created.
2. Multi-line body → line breaks preserved in the rendered thread (plain text).
3. Confirm no edit/delete affordances exist in the UI and no such endpoints
   exist in `/openapi.json`.

---

## Contract regeneration checkpoint

After implementation: restart backend → verify `/openapi.json` shows the new
routes and `awaiting_response` → `cd frontend && npm run generate-api` →
`npx tsc --noEmit` clean (no hand-written duplicates — Constitution II/IV).
