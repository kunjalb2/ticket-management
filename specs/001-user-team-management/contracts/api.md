# HTTP API Contract: User & Team Management

**Feature**: `001-user-team-management` | **Date**: 2026-10-30

The authoritative contract for frontend↔backend interaction
(Constitution IV). The live OpenAPI schema at `/openapi.json` is generated
from this design; the frontend's TypeScript types are generated from that
schema (research D3). All roles named here refer to the signed-in session's
role. Requests are JSON; the session cookie is set by the server.

**Conventions**

- Base path: `/api`
- Auth: session cookie (research D1). 401 = not signed in / session invalid;
  403 = signed in but insufficient role or team scope (FR-012).
- Errors: `{ "detail": string }` with appropriate 4xx status.
- Every endpoint below validates role server-side; client-side hiding of UI
  is convenience only.
- Passwords are never accepted back or returned in any response (FR-019).

## Auth

### POST /api/auth/login

Public (rate-limited per research D4).

Request: `{ "email": string, "password": string }`

- 200: sets session cookie; returns `{ "user": UserPublic }`. Failed login:
  401 with generic "Invalid email or password" (no user-existence leak).
  Locked email: 429 with retry window.

### POST /api/auth/logout

Any authenticated user. 204: deletes the session.

### GET /api/auth/me

Any authenticated user. 200: `UserPublic` (role, team summary, active status).

## Teams — Super Admin only

### POST /api/teams

Role: `super_admin`.
Request: `{ "name": string (unique, 1–80), "description"?: string (≤500) }`
- 201: `Team`
- 409: duplicate name

### GET /api/teams

Role: `super_admin`. Query: `?include_inactive=bool (default true)`.
200: `Team[]` (each includes leader summaries and member count).

### GET /api/teams/led

Role: `team_leader`. Returns the teams the caller leads (leaders may lead
several — the roster screen needs their ids). 200: `{ id, name }[]`.

### GET /api/teams/{team_id}

Role: `super_admin`. 200: `Team` | 404.

### PATCH /api/teams/{team_id}

Role: `super_admin`. Request: any of `{ "name"?, "description"? }`.
200: `Team` | 409 duplicate | 404.

### POST /api/teams/{team_id}/deactivate — POST /api/teams/{team_id}/reactivate

Role: `super_admin`. 200: `Team`. Deactivation blocks new assignments (FR-003).

### POST /api/teams/{team_id}/leaders

Role: `super_admin`. Adds a leader (a team may have any number, FR-004).
Request: `{ "user_id": number }` — must be an active `team_leader`-role user;
leadership is independent of the user's own team membership (FR-005).
- 200: `Team` (leaders list now includes the user) | 422 wrong role or
  inactive user/team | 409 already a leader of this team.

### DELETE /api/teams/{team_id}/leaders/{user_id}

Role: `super_admin`. Removes the leadership assignment.
- 200: `Team` | 404 not a leader of this team.

## Users — Super Admin only

### POST /api/users

Role: `super_admin`.
Request: `{ "full_name", "email", "password" (min 10 chars), "role",
"team_id"? }` — team_id required for leader/member, forbidden for super_admin
(FR-009).
- 201: `UserPublic` | 409 duplicate email | 422 role/team inconsistency or
  inactive team.

### GET /api/users

Role: `super_admin`. Query: `?team_id&role&include_inactive`. 200: `UserPublic[]`.

### GET /api/users/{user_id}

Role: `super_admin`. 200: `UserPublic` | 404.

### PATCH /api/users/{user_id}

Role: `super_admin`. Request: any of
`{ "full_name"?, "email"?, "role"?, "team_id"?, "is_active"? }`.
- 200: `UserPublic`
- 409 duplicate email; 422 inconsistency.
- Deactivating/demoting the last active super_admin → 422 (FR-010).
- Deactivating a signed-in user terminates their sessions immediately (FR-011).

### POST /api/users/{user_id}/reset-password

Role: `super_admin`. Request: `{ "new_password": string }`. 204; deletes the
user's sessions (FR-020).

## Team roster

### GET /api/teams/{team_id}/members

Role: `super_admin` (any team) **or** `team_leader` (only teams they lead —
service verifies a `team_leaders` row exists for caller + team).
200: `MemberPublic[]` (`{ id, full_name, email, role }`). The roster lists
**members** only; leaders who are not members of the team are not included
(US3). 403 for any other caller or a team the leader does not lead (FR-013,
FR-014).

## Skill profile — Support Team member only

### GET /api/me/skill-profile

Role: `team_member` **or** `team_leader` whose team is the Support team.
200: `SkillProfile` | 404 if none yet | 403 for non-Support-team users (FR-016).

### PUT /api/me/skill-profile

Same role gate as GET (create-or-update, FR-017).
Request: `{ "skills": string[] (1–20 non-empty tags), "years_experience":
int 0–50, "bio": string (≤5000) }`
- 200: `SkillProfile` | 422 validation (e.g., empty skills list).

## Shared Schemas (shape reference)

```text
UserPublic   = { id, full_name, email, role, team: TeamSummary | null, is_active }
TeamSummary  = { id, name }
Team         = { id, name, description, is_active, leaders: UserSummary[], member_count }
UserSummary  = { id, full_name }
MemberPublic = { id, full_name, email, role }
SkillProfile = { skills: string[], years_experience, bio, updated_at }
```

## Contract Test Matrix (maps to Constitution III / gate 4)

For every endpoint above, integration tests cover: happy path **and** the
highest-impact error path, plus at minimum: unauthenticated → 401,
non-privileged role → 403 (FR-012), and out-of-scope team access → 403 for
team-scoped endpoints. Password/session fields never appear in any response
body (FR-019).
