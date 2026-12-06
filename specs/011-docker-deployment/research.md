# Phase 0 Research: Docker Packaging & Deployment

Feature: 011-docker-deployment | Date: 2026-12-06

All NEEDS CLARIFICATION items from the spec: **none** (zero markers in spec.md).
The decisions below resolve the design-level unknowns surfaced during planning.

---

## D1: How is the built frontend served in the deployment?

**Decision**: Multi-stage frontend image — Node 20 stage runs `npm ci && npm run
build`, final stage is `nginx:alpine` (or equivalent minimal static server image)
serving `dist/` with an SPA fallback and proxying `/api` to the backend service.

**Rationale**: The frontend's production build is a single-page app with client-side
routing (constitution Principle VIII); a static server *must* resolve deep links
(`/tickets/123`) to `index.html` on refresh or the routed-pages guarantee breaks in
deployment. Proxying `/api` on the same origin means `VITE_API_BASE_URL` stays empty
(its documented "same-origin" default, feature 010) — zero CORS configuration, zero
frontend code changes, and browser behavior identical to the dev-server proxy the
team already uses.

**Alternatives considered**:
- *Serve `dist/` from the FastAPI backend*: couples the API contract to static-file
  concerns, requires a second uvicorn worker concern, and muddies the layering
  (Principle VI). Rejected.
- *`vite preview` in the final image*: requires shipping the full Node runtime +
  devDependencies into the runtime image — directly violates FR-003 (no dev tooling
  in artifacts). Rejected.
- *Node runtime serving `dist/` with a tiny express/static server*: same runtime-size
  problem; more moving parts than one nginx config file. Rejected.

---

## D2: How does the backend apply migrations at startup?

**Decision**: The backend container's start command is `alembic upgrade head &&
uvicorn app.main:app --host 0.0.0.0 --port 8000`; migrations run before the server
binds. The image includes `alembic.ini`, `alembic/`, and the `app` package.

**Rationale**: `alembic/env.py` already sets `sqlalchemy.url` from
`get_settings().database_url`, and Pydantic Settings reads `DATABASE_URL` from the
real environment with higher precedence than any `.env` file — so the container's
`DATABASE_URL` env var flows into Alembic unchanged. No new settings, no migration
code changes (spec assumption: reuse the existing chain `0001`–`0007` verbatim).

**Alternatives considered**:
- *Separate one-shot "migrate" compose service*: one more service and one more image
  entry point for a strictly ordered two-step boot — FR-015 forbids extra services
  and the `&&` chain is simpler (Principle I). Rejected.
- *Application-lifespan migration hook*: hides schema changes inside request-serving
  startup, harder to observe failures, and mixes persistence concerns into the app
  factory. Rejected.

---

## D3: How does startup ordering and readiness work (FR-008, FR-009)?

**Decision**: MySQL runs a built-in healthcheck (`mysqladmin ping`); the backend has
`depends_on: condition: service_healthy`, plus uvicorn's natural retry tolerance on
first requests. The backend gains a **new endpoint `GET /api/health`** returning a
typed `{"status": "ok"}` payload; the frontend's static server proxies `/api` and
optionally reports its own health once serving.

**Rationale**: `mysqladmin ping` can report ready before the server accepts real
connections (the known "ping before init-complete" race), so the backend start
command also tolerates a first `alembic upgrade` failure with a short bounded retry
loop rather than crashing the stack (spec edge case: "database not yet ready"). The
health endpoint is the truthful "ready to serve" signal FR-009 requires and gives
`depends_on`/operators a real check; it must be unauthenticated (it carries no
data — just liveness) so probes can't fail on session handling.

**Alternatives considered**:
- *TCP-port healthcheck on MySQL*: fires before the DB is actually usable; the ping
  plus bounded retry on the backend side covers the race properly. Rejected.
- *App-level DB ping inside `/api/health`*: couples liveness to DB availability — a
  DB outage would then mark the app unhealthy and trigger restart loops that fix
  nothing. Liveness stays process-truth; DB readiness stays in the db service's
  own healthcheck. Rejected.
- *No new endpoint; probe the OpenAPI URL*: abusing a real endpoint as a probe
  creates accidental contract coupling; an explicit health contract is one tiny,
  honest addition (required by spec FR-009 regardless). Rejected.

---

## D4: How are configuration and secrets supplied (FR-005, FR-006)?

**Decision**: Compose declares the settings map with safe local defaults via
`environment:` entries (interpolated from the shell/env-file, e.g.
`${OPENAI_API_KEY:-}`), and documents `.env` beside `docker-compose.yml` as the
per-host override surface (Compose reads it automatically). The DB URL is composed
from `MYSQL_ROOT_PASSWORD` etc. inside the compose file; no credential value is
committed — the committed compose file only contains interpolation syntax and
defaults that are safe-by-design for local use.

**Rationale**: This reuses feature 010's precedence model exactly (real env var >
env file > default) with zero changes to `app/core/config.py`; `docker compose`'
s `.env` file behaves like the project's existing `.env` convention, so operators
learn one mechanism. Parity tests for `backend/.env.example` /
`frontend/.env.example` are untouched — no settings are added or removed.

**Alternatives considered**:
- *Docker secrets / external secret manager*: right for orchestrated clusters; on a
  single host with compose it adds mount ceremonies for no gain at this scope
  (spec assumptions exclude orchestrator concerns). Rejected for this feature.
- *Committing a `docker-compose.override.yml` with values*: an override file invites
  accidental commits of real values; interpolation + documented `.env` keeps the
  committed state value-free (FR-006). Rejected.

---

## D5: What base images / dependency installation does the backend image use?

**Decision**: `python:3.12-slim` base; `pip install` of **runtime dependencies only**
(the `[project] dependencies` from `backend/pyproject.toml`, not the `dev` group —
no pytest, httpx, or mypy in the image, satisfying FR-003). Copy in `app/`,
`alembic/`, `alembic.ini`, and `scripts/` (needed for the documented one-time admin
bootstrap inside the container).

**Rationale**: The dev group is explicitly separate in `pyproject.toml` already;
installing only the runtime group is the smallest change that satisfies FR-003
without restructuring dependency declarations. slim (not alpine) because
`argon2-cffi` and `asyncmy` ship wheels for Debian but would need compiling on
musl — slim is simpler and still small (Principle I).

**Alternatives considered**:
- *`pip install -e .[dev]`*: ships test tooling into production. Rejected (FR-003).
- *alpine base*: smaller, but native-package build complexity (compiler toolchain in
  image = bigger and slower than slim). Rejected.
- *Multi-stage build for the backend*: nothing heavy gets compiled into wheels that
  needs discarding; single-stage slim is simpler. Rejected.

---

## D6: How does the initial administrator get bootstrapped (spec US1 scenario 2)?

**Decision**: The image ships `scripts/create_initial_admin.py`; the operator runs
one documented exec command
(`docker compose exec backend python scripts/create_initial_admin.py ...`) after
first startup, passing name/email/password as arguments/env — documented in
quickstart.md. No auto-seeding, no default credentials baked anywhere.

**Rationale**: Matches the existing non-container bootstrap flow exactly (CLAUDE.md);
auto-seeding an admin with known credentials would be a security regression.

**Alternatives considered**:
- *Auto-create admin on first boot with a generated password printed to logs*:
  surprising, log-scraping UX; manual exec is explicit and reuses an existing,
  tested script. Rejected.

---

## D7: Which host ports are exposed?

**Decision**: Frontend (nginx) publishes one port, `${FRONTEND_PORT:-8080}:80` —
this is the single documented entry point (SC-001). The backend's port is **not**
published by default; it is reachable only through the frontend's `/api` proxy
(same-origin). Direct backend access for local debugging is available via
`docker compose port`/exec or a commented-out ports override.

**Rationale**: One published port is the minimal surface, mirrors the dev model
(browser talks to one origin), and avoids session-cookie scope surprises
(`cookie_secure=false` default works on plain http to one origin).

**Alternatives considered**:
- *Publish 8000 too*: convenient, but invites direct API use that bypasses the
  frontend origin assumptions and widens the exposed surface. Rejected as default.
- *Host-network mode*: not portable. Rejected.

---

## D8: How is "no data loss on upgrade/restart" guaranteed (US3 scenario 4, FR-014)?

**Decision**: A named volume mounted at MySQL's data path is the only state in the
stack; application containers are stateless (sessions live in the DB — already
true of the codebase, satisfying constitution V's no-in-process-state rule). The
upgrade procedure is: rebuild images → `docker compose up -d` (recreates changed
services, volume untouched) → startup migrations apply (D2).

**Rationale**: Named volumes survive container replacement by design; the app
holding no local state makes any component safely replaceable, which is exactly
FR-010's restart requirement.

**Alternatives considered**:
- *Bind mount to a host directory*: host-path-dependent, permission surprises,
  portable only by convention. Named volume is the default-correct choice. Rejected
  as default (documented as an override option).
