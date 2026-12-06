# Quickstart: Dashboards, Ticket Listing & Reporting

**Feature**: `005-dashboards-ticket-listing-reporting` | **Date**: 2026-10-31

End-to-end validation scenarios proving the spec's success criteria. Each
scenario is also covered by automated tests (see "Automated validation"
below); this guide is the manual walkthrough.

## Prerequisites

- Backend running (MySQL reachable, dependencies installed):

  ```powershell
  cd backend
  uvicorn app.main:app --reload
  ```

- Frontend dev server:

  ```powershell
  cd frontend
  npm run dev
  ```

- Seeded data (via the UI or API): a Support team with 1 leader + 2
  members (distinct skill profiles per 004), one regular team with 1
  leader + 2 members, an active category with **Needs Approval = on** and
  one with **Needs Approval = off**, and ~15 tickets across statuses
  (create tickets, approve/reject a few, assign some, walk some through
  in_progress → done / on_hold).
- Signed-in sessions for: a Super Admin, the regular Team Leader, a
  Support Team member, and a regular Team Member.

## Scenario 1 — Each role sees only its own dashboard data (SC-001)

1. Sign in as the **Super Admin** → open the Dashboard page.
   **Expect**: total + per-status counts summing to your seed total; a
   pending-approvals count matching seeded PENDING_APPROVAL tickets; one
   row per team with that team's counts; a workload row per Support member
   (assigned open, completed, avg completion time). No other team's
   members outside these aggregates.
2. Sign in as the regular **Team Leader** → Dashboard.
   **Expect**: team overview counting only tickets raised by their team's
   members; pending queue listing only their team's pending tickets
   (nothing from the other team); decision history listing their own
   approve/reject acts with dates.
3. Sign in as a **Support Team member** → Dashboard.
   **Expect**: assigned tickets grouped by new/in-progress/on-hold/done;
   priority breakdown counting only *their* assigned tickets; teammate's
   tickets appear nowhere.
4. Sign in as a regular **Team Member** → Dashboard.
   **Expect**: only tickets they raised; awaiting-response count = their
   raised tickets still OPEN and unassigned; activity feed newest-first,
   with no events from tickets they didn't raise.

**Fail signal**: any figure that includes out-of-scope tickets, teams, or
members.

## Scenario 2 — Combined filters + priority sort narrow correctly (SC-002)

Using the **Support Team member** account on the Tickets page:

1. Apply **three filters at once** — e.g. Status = Open, Priority = High,
   Created From = 7 days ago — and sort by **Priority** (descending).
   **Expect**: exactly their assigned tickets satisfying all three
   conditions, ordered Critical → High → Medium → Low; tickets matching
   only one or two filters are absent.
2. Add **Category** to the filter set (now 4 filters).
   **Expect**: the result set only shrinks or stays the same — never grows.
3. Search a ticket's ID number.
   **Expect**: that ticket appears (if in scope and matching the other
   filters); search composes with the active filters.
4. Clear all filters.
   **Expect**: full scoped list returns (for this role: created-or-assigned).
5. Sign in as the **Team Leader** and open Tickets.
   **Expect**: their team's raised tickets are visible here (leader-scope
   extension), in addition to their own.
6. As the Support member, manually request an out-of-scope filter (e.g.
   `?team_id=<other team>` via devtools or address bar).
   **Expect**: zero rows or only in-scope rows — the scope never widens.

**Fail signal**: a result set that includes a ticket violating any one of
the active filters; an alphabetical or unstable priority ordering
(same-priority tickets changing relative order between reloads).

## Scenario 3 — Empty states (SC-006)

1. As a Support member with no assignments: Dashboard shows explicit
   zero/empty groups; Tickets with an unmatchable filter shows a
   "no tickets match" message with the active filters visible and a way
   to clear them.
2. As a Team Leader with an empty approval queue: the queue section shows
   an empty state, not an error.

## Automated validation

```powershell
# Backend — integration tests (written first per Constitution III)
cd backend
pytest tests/integration/test_dashboard.py tests/integration/test_ticket_filters.py tests/integration/test_role_matrix.py -v

# Type & migration gates
mypy app
# (no Alembic migration in this feature — schema unchanged; verify:)
alembic check

# Frontend
cd ../frontend
npm run generate-api   # regenerate schema.d.ts from /openapi.json
npx tsc --noEmit
npx vitest run src/features/dashboard src/features/tickets
```

**Expected**: all suites green. The role-matrix tests include the 003
visibility regression cases (existing scopes unchanged) plus the new
leader team-scope cases (research D2).

## Contract verification (Constitution IV)

- `GET /openapi.json` reflects the new `updated_at` field on `Ticket`, the
  new `/api/dashboard` path, and the new query params on `GET /api/tickets`.
- `frontend/src/api/schema.d.ts` regenerated — no hand-written duplicates.
