# Quickstart: Ticket Kanban Board

**Feature**: `009-ticket-kanban-board` | **Date**: 2026-11-07

End-to-end validation walkthrough. Automatable checks live in
`tasks.md`'s test tasks; this guide is the manual proof for the spec's
success criteria (SC-001..SC-006) and doubles as the review demo script.

## Prerequisites

```bash
# 1. MySQL 8 on localhost:3306 (root, no password)
# 2. Apply migrations (includes 0007_notification_status_changed_type)
cd backend
.venv/Scripts/alembic upgrade head

# 3. Bootstrap the Super Admin (if not present)
INITIAL_ADMIN_NAME="System Admin" INITIAL_ADMIN_EMAIL=admin@ticket.local \
INITIAL_ADMIN_PASSWORD=change-me-please .venv/Scripts/python scripts/create_initial_admin.py

# 4. Run the backend on :8000
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000

# 5. Frontend on :5173 (separate terminal)
cd ../frontend
npm install          # picks up the new @dnd-kit/core dependency
npm run generate-api # regenerate src/api/schema.d.ts from the live OpenAPI
npm run dev
```

## Seed scenario (via the UI or API, as an admin)

1. Log in as Super Admin. Create a team named **Support**; add a Team Leader
   for it and two Team Members (**S** = support member, **C** = a regular
   member in any team).
2. Create an active, non-approval category.
3. As **C**, raise 3 tickets; as Super Admin, assign all 3 to **S**; use the
   detail view to move one to `in_progress`, one stays `open`, and leave the
   third `open`.
4. As **C**, post a **question** comment on the `in_progress` ticket (leave
   it unanswered).
5. Raise one more ticket from **C** in an approval-required category so it
   sits in `pending_approval`.

## Walkthrough

### A. Support board renders + drag persists (SC-001, SC-005)

1. Log in as **S** → navigate **Tickets → Board** (URL `/tickets/board`).
2. **Expect**: four columns — Open, In Progress, On Hold, Done — each with a
   count in the header; the `pending_approval` ticket is nowhere; the
   `in_progress` card shows an unanswered-question indicator.
3. Drag the `in_progress` card to **On Hold** → card moves immediately,
   success toast appears.
4. **Refresh the browser** → the card is still in On Hold.

### B. Audit + notification parity (SC-003)

5. Open that ticket's detail → history shows a `status_changed` entry with
   actor **S**, `in_progress → on_hold`, and the board-method note
   (`source: board`).
6. Log in as **C** → notification bell shows an unread
   "Ticket #… status changed to on_hold" for the creator.

### C. Invalid drop reverts cleanly (SC-002)

7. As **S**, drag the On Hold card toward **Open** (not a legal transition)
   → Open renders as a disallowed target while dragging; the drop is not
   accepted. (If forced via a stale UI, the card reverts with the server's
   "legal next status" message.)
8. Drag the On Hold card to **Done** → succeeds; verify history + creator
   notification again. Done cards are not draggable afterwards (terminal).

### D. Manual parity

9. From the ticket detail view (as **S** or Super Admin), change a status
   with the existing control → history row has `detail: null` (no board
   note) and the creator notification fires identically — proving FR-012
   parity.

### E. Member read-only board (SC-004)

10. Log in as **C** → Board. **Expect**: all of C's own tickets across six
    columns including Pending Approval and Rejected; nobody else's tickets;
    column counts correct.
11. Attempt to drag any card → nothing moves (no drag sources registered).
12. Click a card → lands on `/tickets/{id}` detail.

### F. Board is routed and responsive (SC-006)

13. On `/tickets/board`, press refresh → same board reloads (URL identity).
14. Narrow the viewport → columns keep left-to-right order and the board
    scrolls horizontally (no stacking).
15. Tab to a card and activate keyboard drag (dnd-kit keyboard sensor) →
    move to a valid column → same result as pointer drag.

### G. Roles without a board

16. Log in as Team Leader or Super Admin → no **Board** nav entry; visiting
    `/tickets/board` directly is blocked by the role guard.

## Test commands (CI-shaped proof)

```bash
cd backend && .venv/Scripts/python -m pytest && .venv/Scripts/python -m mypy app
cd frontend && npm run test && npx tsc --noEmit && npm run build
```

Baseline note: 9 `MissingGreenlet` AI-rig integration tests fail on this
machine regardless of code changes (known pre-existing baseline) — do not
attribute them to this feature.
