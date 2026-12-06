# Quickstart: Issue Category Management — End-to-End Validation

**Feature**: `002-issue-category-management` | **Date**: 2026-10-30

Runnable scenarios proving the feature works end-to-end, mapped to the spec's
Success Criteria (SC-001…SC-005). Command details (exact fixture bodies,
component markup) belong to `tasks.md`/implementation; this guide stays at
the validate-and-observe level.

## Prerequisites

1. 001-user-team-management fully working (this feature reuses its auth,
   roles, and database — spec assumption).
2. MySQL 8 running; backend configured via environment as in 001.
3. From `backend/`: `alembic upgrade head` — applies migration `0002` that
   creates `categories` (data-model.md). `alembic downgrade -1` then
   `upgrade head` must both succeed (Constitution V gate).
4. Backend and frontend running as in 001's quickstart; frontend typed API
   regenerated from the running backend's `/openapi.json`
   (`npm run generate-api`).
5. Accounts: the bootstrapped Super Admin, plus one Team Leader and one Team
   Member (any team) from 001 for the role matrix checks.

## Run

- Backend: `uvicorn app.main:app --reload` (from `backend/`) →
  `http://localhost:8000`, docs at `/docs`.
- Frontend: `npm run dev` (from `frontend/`) → `http://localhost:5173`.

## Automated tests (should pass before manual scenarios)

```bash
cd backend  && pytest              # unit + API integration (role matrix in contracts/api.md)
cd frontend && npm run test        # Vitest + React Testing Library
cd backend  && mypy app            # strict type gate (Constitution II)
cd frontend && npx tsc --noEmit    # strict type gate
```

## Scenario 1 — Create five categories with mixed flags, no DB access (SC-001)

1. Sign in at the frontend as the Super Admin; open the Categories page.
2. Create, in turn: "Bug" (Needs Approval ✓), "Feature Request" (✗), "Access
   Request" (✓), "Infra Issue" (✗), "Data Fix" (✓) — descriptions optional.
3. **Expected**: all five appear as active with their flags shown; total
   elapsed interaction < 3 minutes; no step touched MySQL directly.
4. Attempt to create "  bug  " (leading/trailing spaces, different case) →
   rejected: name already in use (FR-004).
5. Attempt to create a category with a blank name → rejected with a
   validation message.

## Scenario 2 — Flag retrievable by category ID (SC-002, SC-005)

1. In the API docs (or as any signed-in user), GET `/api/categories/{id}` for
   "Bug" → `needs_approval: true`; for "Infra Issue" → `false`; the returned
   flag always equals the last saved value.
2. As Super Admin, PATCH "Bug" to `needs_approval: false` → the very next
   GET-by-ID returns `false` (one-subsequent-request visibility, SC-005).
3. PATCH "Bug" again sending only `{"needs_approval": false}` → stays false;
   PATCH with `{}` (no fields) → nothing changes — absent is never treated as
   false (FR-007).
4. GET `/api/categories/99999` → 404; no approval value is ever returned for
   an unknown ID (spec edge case).

## Scenario 3 — Deactivation preserves history (SC-003, FR-008/FR-009/FR-010)

1. As Super Admin, note "Bug"'s ID, name, and flag; deactivate it.
2. GET `/api/categories/{bug_id}` (as the Team Member this time) → 200 with
   the **original name and flag**, `is_active: false` — history intact.
3. GET `/api/categories` as the Team Member → "Bug" no longer listed (active
   only); the Super Admin's list with `include_inactive=true` still shows it.
4. Attempt to create a new category named "Bug" → 409: the deactivated
   category still reserves its name (FR-010).
5. Reactivate "Bug" → active again, same name/description/flag as before
   deactivation; visible again in the staff list.
6. Deactivate "Bug" twice → second call succeeds with no change
   (idempotent, research D7).

## Scenario 4 — Server-side role enforcement (SC-004, FR-011/FR-012)

1. Sign in as the Team Member. The Categories page shows the active list
   (read-only). Attempt create/edit/deactivate via the UI and then directly
   against the API (devtools) → every mutation attempt rejected (401/403 per
   contracts/api.md), no data changes — including API calls that bypass the
   UI entirely.
2. Repeat the mutation attempts as the Team Leader → same rejections.
3. Unauthenticated calls to any `/api/categories` endpoint → 401.

## Done When

All four scenarios pass on a fresh database (after `alembic downgrade base`
→ `upgrade head` succeeds cleanly), and both test suites, mypy, and
`tsc --noEmit` are clean.
