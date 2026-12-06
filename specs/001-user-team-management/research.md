# Research: User & Team Management

**Feature**: `001-user-team-management` | **Date**: 2026-10-30

Resolves all technical unknowns for the plan. The stack itself (FastAPI,
MySQL, Pydantic v2, SQLAlchemy 2.0 async, Alembic, React + TS + Vite +
Tailwind + TanStack Query) is fixed by the constitution; decisions below are
within-stack choices.

## D1: Session mechanism — server-side sessions in MySQL, token in httpOnly cookie

**Decision**: On login, issue a random opaque token, store its hash in a
`sessions` table with expiry, and set it as an `HttpOnly; Secure; SameSite=Lax`
cookie. Every request authenticates by looking up the token server-side.
Logout and deactivation delete the session row.

**Rationale**: FR-011/FR-020 require immediate session termination on
deactivation and password reset — only server-side sessions can revoke
instantly. Constitution V forbids in-process state; the `sessions` table keeps
this horizontally scalable across workers.

**Alternatives considered**:
- Stateless JWT in cookie — revocation (FR-011) needs a denylist, which
  reintroduces shared state anyway; rejected as more moving parts.
- JWT with short TTL only — deactivation would leave sessions valid for up to
  the TTL, violating FR-011's "stops working immediately" (SC-005).

## D2: Password hashing — argon2id via `argon2-cffi`

**Decision**: `argon2-cffi` with default OWASP parameters (argon2id).

**Rationale**: Argon2id is the current OWASP-recommended password hash;
`argon2-cffi` is the standard maintained binding. Satisfies FR-019 (one-way,
never reversible/plaintext).

**Alternatives considered**: bcrypt (acceptable but pre-argon2),
`passlib` (unmaintained; wraps libraries anyway — extra layer violates
Principle I).

## D3: Frontend API types — generated from OpenAPI via `openapi-typescript` + `openapi-fetch`

**Decision**: A script regenerates `frontend/src/api/schema.d.ts` from the
backend's `/openapi.json`. All frontend requests go through `openapi-fetch`,
which is fully typed against that schema.

**Rationale**: Makes the OpenAPI schema the single source of truth for
frontend types (Constitution II), with zero hand-written duplicate types
drifting from the contract (Constitution IV).

**Alternatives considered**: `orval`/`openapi-generator` (generate full
client code — heavier, more generated surface than needed),
hand-written types (violates II/IV).

## D4: Failed-login rate limiting — DB-backed attempt counter per email

**Decision**: A `login_attempts` table records failed attempts per email;
after 5 failures within 15 minutes, login for that email is locked for
15 minutes (successful login clears the counter).

**Rationale**: Satisfies FR-020 simply, and being DB-backed it survives
worker restarts and multi-worker deployments (Constitution V). No extra
dependency.

**Alternatives considered**: `slowapi`/in-memory limiter — in-process state
violates Constitution V and doesn't share state across workers.

## D5: First Super Admin bootstrap — env-driven CLI script

**Decision**: `backend/scripts/create_initial_admin.py`, run manually after
first migration. Reads name/email/password from environment variables,
refuses to run if an active Super Admin already exists.

**Rationale**: Keeps bootstrap out of the HTTP surface (no unauthenticated
"create first admin" endpoint to abuse). Assumption in spec.md requires
1–2 pre-existing Super Admins.

**Alternatives considered**: Alembic data migration with a default password
(passwords in migration history is a bad practice), interactive prompt
(awkward in containers).

## D6: MySQL async driver — `asyncmy`

**Decision**: `asyncmy` as the SQLAlchemy async dialect driver for MySQL
(`mysql+asyncmy://`).

**Rationale**: Actively maintained, performant pure-async driver for
SQLAlchemy 2.0 async; the recommended choice in current SQLAlchemy docs for
MySQL.

**Alternatives considered**: `aiomysql` (older, wraps PyMySQL; fine but
slower and less actively maintained), `mysql-connector-python` (sync-first).

## D7: Frontend unit testing — Vitest + React Testing Library

**Decision**: Vitest for frontend unit/component tests; colocated `*.test.tsx`.

**Rationale**: Native Vite integration (no second bundler config — Principle
I), fast, and RTL is the standard for React behavior testing. The
constitution names pytest for the backend and leaves the frontend runner
open; Vitest is the within-stack default.

**Alternatives considered**: Jest (requires separate ts/babel config for
Vite projects).

## D8: Role enforcement pattern — FastAPI dependencies

**Decision**: A `require_role(*roles)` dependency plus explicit team-scope
checks inside services. Routers declare their required role in the
dependency; services re-verify team ownership where relevant (e.g., leader
can only read own team's roster).

**Rationale**: Enforcement lives in one auditable place per endpoint
(FR-012, Constitution IV); declaring it in the dependency signature makes
each endpoint's permission requirement visible at a glance and testable via
contract tests that call every endpoint with every wrong role.

**Alternatives considered**: Decorators on service functions (hides
authorization from the API surface), middleware path matching (route-coupled,
brittle).

## D9: Team leadership — many-to-many `team_leaders` junction table

**Decision**: Leadership is a separate `team_leaders` junction table with
composite PK `(team_id, user_id)`, both foreign keys. No `leader_id` column
on `teams`. The service verifies on write that the user is active and holds
the `team_leader` role; leadership is independent of the user's own team
membership. No limit on leaders per team or teams per leader.

**Rationale**: The user clarified (2026-10-30) that teams have multiple
leaders and one person may lead several teams, so a single FK column cannot
represent the relationship. The composite PK prevents duplicate assignments
concurrently; role/active checks live in the service so the API can return
meaningful 4xx errors (FR-004, FR-005).

**Alternatives considered**: single `leader_id` FK (original design —
invalid after clarification), `is_leader` flag on a membership table
(conflates leadership with membership, which the clarification decouples;
also can't represent leading a team you're not a member of).

## D10: OpenAPI contract availability — `/openapi.json` served by FastAPI; no versioning in this feature

**Decision**: Single API namespace `/api`; no API versioning (v1 prefix) yet.

**Rationale**: Internal tool with a frontend and backend that deploy together;
versioning is speculative generality (Principle I). Revisit if external
consumers appear.

**Alternatives considered**: `/api/v1` prefix now (cheap, but implies a
versioning policy we don't yet need).
