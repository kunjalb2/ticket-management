# Quickstart: User & Team Management — End-to-End Validation

**Feature**: `001-user-team-management` | **Date**: 2026-10-30

Runnable scenarios proving the feature works end-to-end, mapped to the spec's
Success Criteria (SC-001…SC-005). Command details (exact package installs,
fixture bodies) belong to `tasks.md`/implementation; this guide stays at the
validate-and-observe level.

## Prerequisites

1. Python 3.12, Node 20+, and a running MySQL 8 instance.
2. Backend configured via environment (Pydantic Settings):
   `DATABASE_URL` (MySQL), `SESSION_SECRET`-class settings as needed —
   secrets are env-only, never committed (Constitution / stack rules).
3. From `backend/`: create venv, install deps, run `alembic upgrade head`
   (initial schema per data-model.md).
4. Bootstrap the first Super Admin:
   `python scripts/create_initial_admin.py` with admin env vars set
   (research D5). Prints nothing sensitive on success.
5. From `frontend/`: install deps. For development, generate the typed API
   client from the running backend's `/openapi.json` (research D3).

## Run

- Backend: `uvicorn app.main:app --reload` (from `backend/`) →
  `http://localhost:8000`, docs at `/docs`.
- Frontend: `npm run dev` (from `frontend/`) → `http://localhost:5173`.

## Automated tests (should pass before manual scenarios)

```bash
cd backend  && pytest              # unit + API integration (contract matrix in contracts/api.md)
cd frontend && npm run test        # Vitest + React Testing Library
cd backend  && mypy app            # strict type gate (Constitution II)
cd frontend && npx tsc --noEmit    # strict type gate
```

## Scenario 1 — Full provisioning, no DB access (SC-001)

1. Sign in at the frontend as the bootstrapped Super Admin.
2. Create team "PHP" (description optional) → appears active, no leader.
3. Create user A: role Team Leader, team PHP → appears in roster.
4. Assign user A as a leader of PHP → team lists user A among its leaders.
5. Create users B, C, D: role Team Member, team PHP.
6. **Expected**: total elapsed interaction < 5 minutes; at no point did any
   step require touching MySQL directly; duplicate-name attempt for a second
   "PHP" team is rejected with a clear message.

## Scenario 2 — Server-side role enforcement (SC-002)

1. Sign in as user B (Team Member). Attempt team creation and user creation
   (via UI and/or direct API calls from the browser devtools).
2. **Expected**: every attempt is rejected (401/403 per contracts/api.md) and
   no data changes — including attempts made directly against the API,
   bypassing the UI.
3. Sign in as a Team Leader of PHP; request Java's member roster directly via
   API → 403 (they do not lead Java); PHP's roster → 200 (SC-003).

## Scenario 3 — Leader roster read-only (US3)

1. As PHP's leader, open the team member list → shows exactly B, C, D with
   name, email, role. No edit controls function (server rejects mutations).

## Scenario 4 — Support skill profile (SC-004)

1. Create a Support team; create user E as its Team Member.
2. As E, save a profile: skills `["Database", "QA"]`, 5 years, a short bio.
3. Sign out, sign in again → values returned exactly as entered; elapsed
   interaction < 2 minutes.
4. Submit an empty skills list → rejected with a validation message.
5. Sign in as user B (non-Support team) → skill-profile endpoints return 403.

## Scenario 5 — Deactivation semantics (SC-005, FR-010, FR-011)

1. While user B is signed in, as Super Admin deactivate B → B's next request
   fails (session terminated).
2. Attempt to sign in as B → rejected. Reactivate B → sign-in works.
3. Attempt to deactivate the only active Super Admin → rejected with an
   explanatory message.
4. Attempt 6 wrong-password logins for B's email → attempts 6+ get a
   rate-limit response (FR-020).

## Done When

All five scenarios pass on a fresh database, and both test suites, mypy, and
`tsc --noEmit` are clean.
