# Quickstart: Ticket Lifecycle — End-to-End Validation

**Feature**: `003-ticket-lifecycle` | **Date**: 2026-10-30

Runnable scenarios proving the feature works end-to-end, mapped to the spec's
Success Criteria (SC-001…SC-005). Command details (exact fixture bodies,
component markup) belong to `tasks.md`/implementation; this guide stays at
the validate-and-observe level.

## Prerequisites

1. 001-user-team-management and 002-issue-category-management fully working
   (this feature reuses their auth, roles, teams, and categories — spec
   dependency).
2. MySQL 8 running; backend configured via environment as in 001.
3. From `backend/`: `alembic upgrade head` — applies migration `0003` that
   creates `tickets` and `ticket_history` (data-model.md).
   `alembic downgrade -1` then `upgrade head` must both succeed
   (Constitution V gate).
4. Backend and frontend running as in 001's quickstart; frontend typed API
   regenerated from the running backend's `/openapi.json`
   (`npm run generate-api`).
5. Data setup (through existing 001/002 screens):
   - A team named **Support** with at least one **Team Leader** (the
     designated approver — research D1) and two **Team Members** (assignee
     A and assignee B).
   - One non-Support team with a Team Member (requester).
   - Categories: one with "Needs Approval" **true** (e.g., "Access
     Request"), one with **false** (e.g., "Infra Issue") — from 002's
     screens.

## Run

- Backend: `uvicorn app.main:app --reload` (from `backend/`) →
  `http://localhost:8000`, docs at `/docs`.
- Frontend: `npm run dev` (from `frontend/`) → `http://localhost:5173`.

## Automated tests (should pass before manual scenarios)

```bash
cd backend  && pytest              # unit (state machine + service) + API integration + role matrix
cd backend  && mypy app            # strict type gate (Constitution II)
cd frontend && npm run test        # Vitest + React Testing Library
cd frontend && npx tsc --noEmit    # strict type gate
```

The state-machine unit test exhaustively checks all 30 ordered pairs of the
six statuses against FR-018's edge list; the integration tests replay
SC-001/SC-002 as API journeys and the full role matrix from contracts/api.md.

## Scenario 1 — Approval-needed ticket rejected with reason (SC-001)

1. Sign in as the requester (non-Support Team Member) → create a ticket in
   "Access Request" (needs approval), priority High.
   **Observe**: ticket appears with status `pending_approval`; its history
   shows one `created` entry (actor = requester, timestamp).
2. Sign in as the Support Team Leader → open the approvals queue
   (`?status=pending_approval`). **Observe**: the ticket is listed.
3. Reject it with reason "Duplicate of an existing request".
   **Observe**: status becomes `rejected`; `rejection_reason` is set; history
   gains a `rejected` entry (actor = leader, from/to statuses, reason).
4. Sign back in as the requester → open the ticket. **Observe**: still
   visible with the rejection reason (FR-009); every action button is gone;
   history shows creation → rejection.
5. Attempt (via `/docs` or direct request) any further action on it —
   approve, assign, or status change. **Observe**: all refused as terminal
   (SC-003).
6. Sign in as a *non-designated* team leader and attempt the same rejection
   on a fresh pending ticket. **Observe**: 403 (FR-008, role matrix).
7. As the Support Team Leader, attempt to approve a ticket you created
   yourself in the approval-needed category. **Observe**: 403 — creators can
   never decide their own tickets (FR-008).

## Scenario 2 — No-approval ticket walked to DONE (SC-002)

1. Sign in as the requester → create a ticket in "Infra Issue" (no approval).
   **Observe**: status `open` immediately; no approval step anywhere.
2. Sign in as Super Admin (or Support Team Leader) → assign it to Support
   member A. **Observe**: `assigned_to` = A, status **still** `open`
   (assignment never transitions — spec assumption); history gains an
   `assigned` entry with actor, timestamp, previous assignee (none) → A.
3. Sign in as Support member A → move it `in_progress`. **Observe**: status
   changes; history records `open → in_progress`.
4. Move it `on_hold`, then back `in_progress`, then `done`. **Observe**: each
   step recorded with from/to statuses and actor.
5. Attempt `done → in_progress`. **Observe**: refused with a message naming
   the legal transitions from `done` (none — terminal) (SC-003, FR-020).

## Scenario 3 — Reassignment and history completeness (SC-004)

1. Continuing Scenario 2's ticket (or a fresh `in_progress` one): as Super
   Admin, reassign from member A to member B while `in_progress`. **Observe**:
   status unchanged, assignee now B, history gains a `reassigned` entry
   (A → B, actor, timestamp). Member B can now perform the next status
   change; member A no longer can (403).
2. Open the full history view. **Observe**: every lifecycle action
   (creation, assignment, reassignment, each status change) appears once, in
   chronological order, each with actor and timestamp (SC-004, FR-023).
3. Attempt (via `/docs`) a PUT/PATCH/DELETE against a history entry.
   **Observe**: no such route exists — 405 (FR-022).

## Scenario 4 — Wrong-role denials (SC-005)

Sign in as a plain Team Member and attempt, in turn: assigning a ticket,
approving a pending ticket, changing the status of a ticket assigned to
someone else. **Observe**: each is refused 403 with a role-based
explanation — zero successful wrong-role actions (SC-005; the role matrix in
contracts/api.md is the exhaustive checklist, also enforced by
`test_ticket_role_matrix.py`).

## Scenario 5 — Concurrent conflicting actions (spec edge case)

With two browser sessions (Super Admin and Support Team Leader), issue a
reassign and a reject-style conflicting mutation on the same ticket at the
same moment. **Observe**: exactly one succeeds; the other reports the
status conflict; the history contains exactly one entry for the winner and
no partial rows (research D4).
