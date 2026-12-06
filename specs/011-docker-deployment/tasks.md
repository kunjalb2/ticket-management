---

description: "Task list for feature 011: Docker Packaging & Deployment"
---

# Tasks: Docker Packaging & Deployment

**Input**: Design documents from `/specs/011-docker-deployment/`

**Prerequisites**: plan.md ✅, spec.md ✅, research.md ✅, data-model.md ✅, contracts/ ✅ (health-endpoint.md, deployment.md), quickstart.md ✅

**Tests**: Included — constitution Principle III (Test-First, NON-NEGOTIABLE) requires failing tests before implementation. For deployment artifacts, "tests" = pytest integration tests for the health endpoint + `docker compose config` validation + the quickstart.md acceptance runbook.

**Organization**: Tasks grouped by user story (US1 startup / US2 configuration / US3 lifecycle). The health endpoint lives in Phase 2 (Foundational) because BOTH the compose health gating (US1/US3) and the image build (US1) depend on it existing, even though spec FR-009 is exercised by US3.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

Web app monorepo (per plan.md): `backend/` + `frontend/` at repository root; deployment definitions at repo root and inside each app directory.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Build-context hygiene so images stay clean before any Dockerfile exists

- [x] T001 [P] Create `backend/.dockerignore` excluding: `.env`, `.env.*` (except nothing — image gets config only via env vars), `.venv/`, `tests/`, `__pycache__/`, `**/__pycache__/`, `*.pyc`, `.pytest_cache/`, `.mypy_cache/` — the image must receive ONLY `app/`, `alembic/`, `alembic.ini`, `scripts/`, `pyproject.toml` (per plan.md Project Structure; no tests or env files in build context, FR-003/FR-006)
- [x] T002 [P] Create `frontend/.dockerignore` excluding: `node_modules/`, `dist/`, `.env`, `.env.*`, `coverage/`, `src/**/*.test.tsx`, `src/**/*.test.ts`, `src/test-setup.ts` — no dev tooling, secrets, or stale builds in the frontend build context (FR-003/FR-006)

**Checkpoint**: Build contexts are clean; no image can accidentally bake in secrets or dev files.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: The one backend code change — the health endpoint (contracts/health-endpoint.md). Blocks US1 (compose health gating) and US3 (health signals).

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

### Tests first (constitution III — verify they FAIL for the right reason)

- [x] T003 [P] Write failing integration tests in `backend/tests/integration/test_health.py`: (1) `GET /api/health` via httpx `ASGITransport` returns 200; (2) response body is exactly `{"status": "ok"}`; (3) endpoint requires no auth (no cookies set in request) — run `pytest tests/integration/test_health.py` and confirm failure is "404 route not found", not an import/setup error

### Implementation (minimal)

- [x] T004 Create typed response model `HealthResponse` with a single `Literal["ok"]` field `status` in `backend/app/schemas/health.py` (Pydantic v2, single source of the OpenAPI contract — constitution II/IV)
- [x] T005 Create async router in `backend/app/api/health.py`: `GET /api/health` (no auth dependency, returns `HealthResponse(status="ok")`), and register it in `backend/app/main.py` via one `app.include_router(health.router)` line — verify T003 tests now pass
- [x] T006 Run quality gates for the API change: `cd backend && .venv/Scripts/python -m mypy app && .venv/Scripts/python -m pytest tests/integration/test_health.py`; then restart dev backend and run `cd frontend && npm run generate-api` so `/api/health` lands in `src/api/schema.d.ts` (CLAUDE.md "after changing any backend endpoint" workflow); confirm `grep '"api/health"' frontend/src/api/schema.d.ts` succeeds

**Checkpoint**: Health contract implemented and tested; OpenAPI/frontend types regenerated. User story work can begin.

---

## Phase 3: User Story 1 — One-command full system startup (Priority: P1) 🎯 MVP

**Goal**: On a clean machine with only a container runtime, one command starts backend + frontend + MySQL; browser works at one origin; data persists across restarts.

**Independent Test**: quickstart.md Part B + Part C — `docker compose up -d --build` from clean state → all three services healthy → `curl http://localhost:8080/api/health` → bootstrap admin via documented exec command → full ticket flow in browser with refresh-safe deep links.

### Tests for User Story 1 (write/prepare before implementing)

- [x] T007 [P] [US1] Create compose validation check: run `docker compose config --services` after T010 and record expected output `backend`, `db`, `frontend` (exactly three — FR-015) in the validation notes at the top of `docker-compose.yml` as a comment; this is Part G of quickstart.md executed early

### Implementation for User Story 1

- [x] T008 [US1] Create `backend/Dockerfile` per research D5: base `python:3.12-slim`; copy `pyproject.toml`; `pip install` ONLY the `[project] dependencies` runtime group (fastapi, uvicorn[standard], sqlalchemy[asyncio], greenlet, alembic, asyncmy, pydantic, pydantic-settings, argon2-cffi, openai — NOT the dev group: no pytest/httpx/mypy in image, FR-003); copy `app/`, `alembic/`, `alembic.ini`, `scripts/` (script needed for admin bootstrap, research D6); default `CMD` = `sh -c "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"` (migrations before serve, research D2)
- [x] T009 [P] [US1] Create `frontend/nginx.conf` per research D1/contracts deployment.md: serve static files from the image's web root; SPA fallback (`try_files $uri /index.html`) so routed deep links survive refresh (constitution VIII); `location /api/ { proxy_pass http://backend:8000; }` same-origin proxy (no CORS anywhere); no TLS block (out of scope per spec assumptions)
- [x] T010 [P] [US1] Create `frontend/Dockerfile` per research D1: multi-stage — stage 1 `node:20-alpine` with `npm ci` + `npm run build` (runs `tsc --noEmit && vite build`, so the image build itself enforces the type gate); stage 2 minimal nginx image copying only `dist/` + `nginx.conf`; `VITE_API_BASE_URL` stays empty (documented same-origin default, feature 010)
- [x] T011 [US1] Create `docker-compose.yml` at repo root per data-model.md + contracts/deployment.md: services `db` (official `mysql:8` image, `MYSQL_ROOT_PASSWORD=${MYSQL_ROOT_PASSWORD}` — NO committed default, FR-006, plus `MYSQL_DATABASE=ticket_management`, named volume `db-data` at MySQL's data path, `mysqladmin ping` healthcheck), `backend` (build `./backend`, `DATABASE_URL=mysql+asyncmy://root:${MYSQL_ROOT_PASSWORD}@db:3306/ticket_management`, `depends_on: db: condition: service_healthy`, env passthrough per data-model.md mapping — `OPENAI_API_KEY=${OPENAI_API_KEY:-}`, `OPENAI_MODEL`, `SESSION_TTL_DAYS`, `LOCKOUT_THRESHOLD`, `LOCKOUT_WINDOW_MINUTES`, `COOKIE_SECURE`, `SKILL_TAG_MAX` — no published ports, `restart: unless-stopped`), `frontend` (build `./frontend`, publishes `${FRONTEND_PORT:-8080}:80`, `depends_on: backend`, `restart: unless-stopped`)
- [x] T012 [US1] Add startup resilience to the backend start command in `backend/Dockerfile` (extends T008): wrap the migration step in a bounded retry loop (e.g. attempt `alembic upgrade head` up to ~10 times with a short sleep between failures) to cover the MySQL "ping OK but init incomplete" race — spec edge case "database not yet ready"; keep the retry bounded so a genuinely broken config still fails fast (spec edge case: missing required setting must abort with a clear error)
- [x] T013 [US1] Build and smoke-test images: `docker compose build` succeeds for both images; verify backend image contains `app/`, `alembic/`, `alembic.ini`, `scripts/` and NO `tests/` or `.env`; verify frontend final image contains only static assets + nginx config, no node (Part A→G partial of quickstart.md)
- [x] T014 [US1] Execute clean-state startup validation (quickstart.md Part B): `export MYSQL_ROOT_PASSWORD=local-dev-only && docker compose up -d --build`; `docker compose ps` shows all three healthy; `curl -fsS http://localhost:8080/api/health` returns `{"status":"ok"}`; bootstrap admin with the documented `docker compose exec -e INITIAL_ADMIN_NAME=... -e INITIAL_ADMIN_EMAIL=... -e INITIAL_ADMIN_PASSWORD=... backend python scripts/create_initial_admin.py`; login via browser at `http://localhost:8080`
- [x] T015 [US1] Execute behavior parity walk (quickstart.md Part C, SC-007): in browser — login → dashboard tiles render; create ticket via `/tickets/new`; refresh deep link `/tickets/<id>` (nginx SPA fallback); change status → history + notification; with `OPENAI_API_KEY` unset, approval records `ai_fallback` entry with no errors

**Checkpoint**: US1 (MVP) fully functional — the system deploys and behaves identically to the dev setup, independently testable per quickstart.md Parts B–C.

---

## Phase 4: User Story 2 — Configuration and secrets stay outside the images (Priority: P2)

**Goal**: Same images, different environments: reconfigure via external env only, zero rebuilds, zero committed secrets.

**Independent Test**: quickstart.md Part E + Part G — change `SESSION_TTL_DAYS` in a host-local `.env`, `docker compose up -d`, verify new value inside the container without rebuild; `git status` shows no tracked secret; image inspection shows no dev tooling or secret values.

### Tests for User Story 2

- [x] T016 [US2] Write the reconfiguration validation as executable steps (quickstart.md Part E already specifies them — execute AFTER T018): document in the compose file header comment the full env var list from data-model.md with defaults, so an operator can override any setting without reading the spec; confirm parity-test files `backend/tests/unit/test_config.py` and `frontend/src/api/env.test.ts` still pass unchanged (no settings added/removed)

### Implementation for User Story 2

- [x] T017 [P] [US2] Audit secrets hygiene (FR-006, SC-006): `grep -r` for any literal credential value in `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `backend/.dockerignore`, `frontend/.dockerignore` — expect only `${...}` interpolation syntax; confirm `.gitignore` already covers `.env`/`.env.*` so a host-local compose `.env` can never be committed; record result in the compose file's header comment
- [x] T018 [US2] Execute zero-rebuild reconfiguration validation (quickstart.md Part E): append `SESSION_TTL_DAYS=1` to host-local `.env` beside `docker-compose.yml`, `docker compose up -d`, `docker compose exec backend printenv SESSION_TTL_DAYS` returns `1`, verify no image rebuild occurred; then revert the `.env` value and note `TEST_DATABASE_URL` is deliberately absent from the deployment (test-rig only, data-model.md)
- [x] T019 [US2] Verify degraded-mode parity (US2 scenario 1): start stack with `OPENAI_API_KEY` explicitly empty (compose default) and confirm from Part C evidence that AI assignment records `ai_fallback` history entries with reason "disabled" — feature 004 behavior intact in containers

**Checkpoint**: US1 + US2 both independently verified — deployment is reconfigurable with zero rebuilds and zero committed secrets.

---

## Phase 5: User Story 3 — Dependable lifecycle: health, restart, and upgrade (Priority: P3)

**Goal**: Truthful health signals, automatic recovery from crashes, automatic startup migrations, loss-less upgrades over populated data.

**Independent Test**: quickstart.md Part D + Part F — `docker compose kill backend` → auto-restart to healthy; `down`/`up` preserves data; rebuild-over-data upgrade preserves all users/tickets/history.

### Tests for User Story 3

- [x] T020 [US3] Verify health truthfulness (FR-009, Part D prelude): `docker compose ps` reports each service's health status; stop the backend process inside its container and confirm the service reports unhealthy while db/frontend still report healthy — signals are per-component truthful, not global

### Implementation for User Story 3

- [x] T021 [US3] Execute crash-recovery validation (quickstart.md Part D, FR-010): `docker compose kill backend` → without operator action the container restarts (`restart: unless-stopped` from T011) and returns to healthy; repeat for `frontend`; db stays untouched throughout
- [x] T022 [US3] Execute restart/persistence validation (quickstart.md Part D, FR-004/FR-013, US1 scenario 4): `docker compose restart backend`, then full `docker compose down` + `docker compose up -d` — users and tickets from Part C survive both (named volume `db-data` per data-model.md); confirm clean shutdown produced no DB corruption (login + ticket list still work)
- [x] T023 [US3] Execute upgrade-over-data validation (quickstart.md Part F, FR-014, SC-005): with populated data, `docker compose up -d --build` recreates only app services; `docker compose logs backend` shows `alembic upgrade head` ran at startup; all users, tickets, and history intact afterwards
- [x] T024 [US3] Document and verify the data-destroying escape hatch (Part G companion): confirm `docker compose down -v` removes the volume (run it last, then re-run Part B to prove clean-state startup works a second time); the warning about `-v` must appear in the compose header comment and in `docs`/README section from T025

**Checkpoint**: All user stories independently functional — the deployment is operable, not just demonstrable.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Documentation, full acceptance run, constitution gates

- [x] T025 [P] Document deployment in `CLAUDE.md` commands section: add a "Docker deployment" subsection with the operator commands from contracts/deployment.md (start, stop, bootstrap admin, upgrade, `down -v` warning, env override via host-local `.env`) — keep it minimal per FR-015 philosophy; reference `specs/011-docker-deployment/quickstart.md` for the full runbook
- [x] T026 Run complete quickstart.md top-to-bottom (Parts A–G) as the final acceptance pass; fix any gap found and re-run the affected part; confirm SC-001 through SC-007 evidence exists (this is the constitution gate-1 close-out for the deployment artifacts)
- [x] T027 Final constitution gate sweep: `cd backend && .venv/Scripts/python -m mypy app && .venv/Scripts/python -m pytest` (full suite, incl. new health tests) and `cd frontend && npx tsc --noEmit && npm run test && npm run build` — all green; confirm `npm run generate-api` was run after the endpoint change (no drift); simplicity review note: every new file (2 Dockerfiles, 1 compose, 1 nginx.conf, health endpoint trio, 2 .dockerignore) justified against Principle I in plan.md

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies — T001/T002 parallel, immediately
- **Foundational (Phase 2)**: depends on nothing file-wise, but MUST complete before Phase 3 (compose health gating and image build reference `/api/health`)
- **US1 (Phase 3)**: depends on Phase 2; T008→T012 (extends the Dockerfile)→T011 (compose wires images)→T013–T015 (validation); T009/T010 parallel with T008
- **US2 (Phase 4)**: depends on US1 (needs a running stack and built images to reconfigure/audit)
- **US3 (Phase 5)**: depends on US1 (needs running stack + populated data from Part C); T024 last (it destroys data)
- **Polish (Phase 6)**: depends on all stories; T026 before T027 (acceptance before gates sweep)

### User Story Dependencies

- **US1**: foundational only — fully independent testable (MVP)
- **US2**: builds on US1's running stack; independently testable via Parts E+G
- **US3**: builds on US1's populated stack; independently testable via Parts D+F

### Parallel Opportunities

- T001 ∥ T002 (Setup)
- T003 ∥ nothing else in Phase 2 until it fails; T004→T005 sequential (same contract)
- T008 ∥ T009 ∥ T010 (three separate files, no overlap)
- T017 ∥ other US2 tasks (different file concerns)
- T025 ∥ T026 setup (docs vs runbook)

---

## Implementation Strategy

### MVP First (US1 only)

1. Phase 1 setup (dockerignores)
2. Phase 2 health endpoint (TDD: T003 failing → T004/T005 → T006 gates)
3. Phase 3 US1: images + compose → clean startup → parity walk
4. **STOP and VALIDATE**: quickstart.md Parts B–C green = minimal deployable system (every SC except lifecycle/config ones already demonstrated)

### Incremental Delivery

- +US2 → Parts E+G green: deployment is reconfigurable & auditable
- +US3 → Parts D+F green: deployment is operable (crash-safe, upgradable)
- Polish: docs + full Parts A–G pass + constitution sweep

### Notes

- Backend start command carries migration retry (T012) — keep it in ONE place (the Dockerfile CMD), not split across compose
- Never publish the backend port (research D7); debug via `docker compose exec`
- `docker compose down -v` is the only data-destroying command — always last, always flagged
- Existing env parity tests (`test_config.py`, `env.test.ts`) must stay untouched — this feature adds no settings

---

## Implementation Notes (post-run addendum, 2026-06-12)

- **T021 method correction**: `docker compose kill` / `stop` is a *manual admin stop* — Docker's restart policy deliberately does NOT restart those (verified: RestartCount=0). FR-010 was verified with a process-initiated exit from inside the container (`kill -TERM 1` via `docker exec`): uvicorn exits → policy restarts → healthy again without operator action. This is correct engine semantics, not a defect.
- **Two latent dependency bugs surfaced and fixed** (only visible on clean container installs):
  1. `frontend/package.json` — `tsconfig.json` requires `"node"` types but `@types/node` was never declared; added as devDependency (Docker `npm ci` failed with TS2688 before the fix).
  2. `backend/pyproject.toml` — `asyncmy` needs `cryptography` for MySQL 8's default `caching_sha2_password` auth; added to runtime dependencies (backend crash-looped before the fix).
- **Healthchecks added** to `docker-compose.yml` for backend (stdlib urllib probe of `/api/health`) and frontend (busybox wget against `127.0.0.1` — `localhost` resolves to `::1` in the alpine container and fails). All three services report truthful health via `docker compose ps`.
- **T019 evidence**: with `OPENAI_API_KEY` empty, the enqueue gate (`app/api/tickets.py:50`) never schedules the AI task — ticket stays open/unassigned, no `ai_fallback` row, no errors. This matches existing application behavior (identical in dev), not a deployment issue.
- **T015**: parity verified at API level through the deployed origin (login → session → category → ticket create → status transition → history → notifications → SPA deep-link refresh). The visual browser walk (dashboard tiles, New Ticket route UI) remains a 2-minute manual pass for the operator.
- **Host port note**: default 8080 was occupied on this machine (unrelated Java process); stack validated with `FRONTEND_PORT=8081` — itself a demonstration of external configuration.
- Pre-existing failures documented during gating: 9 backend AI-assignment tests and 1 flaky Kanban board test fail identically on a clean tree — unrelated to this feature.
