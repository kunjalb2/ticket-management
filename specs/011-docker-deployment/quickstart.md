# Quickstart & Acceptance Validation: Docker Packaging & Deployment

Feature: 011-docker-deployment | Date: 2026-12-06

This is the feature's acceptance test (constitution gate 1 for deployment
artifacts): execute it top-to-bottom after implementation. It validates every
spec success criterion that is checkable on one host. Details of what each piece
does live in [research.md](./research.md), [data-model.md](./data-model.md) and
[contracts/](./contracts/) — this file stays a runbook.

## Prerequisites

- A container runtime with Compose support (`docker` + `docker compose`).
- For the "clean machine" claim (SC-001): none of the project's usual
  prerequisites — no local Python venv, no local MySQL, no Node modules installed.
- Optional: existing non-container test suite still passes if you have the dev
  rig (`backend/.venv`, local MySQL) — deployment work must not break it.

## Part A — Unit-level gates (before building images)

```bash
cd backend
.venv/Scripts/python -m pytest tests/integration/test_health.py   # new tests, written FIRST, pass
.venv/Scripts/python -m mypy app                                   # clean
cd ../frontend && npx tsc --noEmit && npm run test                 # untouched, still green
```

Restart backend + `npm run generate-api` so `/api/health` appears in the
generated contract (health-endpoint.md obligation 2). Verify:
`grep '"api/health"' frontend/src/api/schema.d.ts` succeeds.

## Part B — Clean-state startup (SC-001, SC-002, US1)

```bash
export MYSQL_ROOT_PASSWORD='local-dev-only'        # the one required input
docker compose up -d --build
docker compose ps                                   # expect db, backend, frontend all healthy
curl -fsS http://localhost:8080/api/health          # expect {"status":"ok"}
```

Expected: first run completes in under ~3 minutes excluding base-image pull time;
browser at `http://localhost:8080` shows the app login.

Bootstrap the administrator (US1 scenario 2):

```bash
docker compose exec -e INITIAL_ADMIN_NAME="System Admin" \
  -e INITIAL_ADMIN_EMAIL=admin@ticket.local \
  -e INITIAL_ADMIN_PASSWORD=change-me-please \
  backend python scripts/create_initial_admin.py
```

Expected: success message; login via the browser works.

## Part C — Behavior parity (SC-007, US1 scenario 3)

Through the browser at `http://localhost:8080`, exercise one full flow and confirm
identical behavior to the dev setup:

1. Login → Dashboard loads (role-aware tiles render).
2. Create a ticket (New Ticket route) → appears in list with correct status.
3. Deep-link check (constitution VIII in deployment): open `/tickets/<id>` and
   press browser refresh → same view re-renders (nginx SPA fallback works).
4. Change ticket status → history entry + participant notification behave as usual.

Also confirm the degraded AI path (US2 scenario 1): with `OPENAI_API_KEY` unset
(default), ticket approval records an `ai_fallback` history entry — no errors.

## Part D — Persistence & lifecycle (SC-004, FR-004, FR-010, FR-013)

```bash
docker compose restart backend      # data still present after restart
docker compose kill backend         # force-crash: container auto-restarts, becomes healthy
docker compose down                 # clean stop
docker compose up -d                # users + tickets from Part C still present (US1 scenario 4)
```

## Part E — Zero-rebuild reconfiguration (SC-003, US2)

```bash
echo 'SESSION_TTL_DAYS=1' >> .env   # host-local .env next to docker-compose.yml
docker compose up -d                # recreate only affected service
docker compose exec backend printenv SESSION_TTL_DAYS   # expect 1, no rebuild happened
git status                           # .env is untracked (FR-006)
```

## Part F — Upgrade over populated data (SC-005, FR-014)

```bash
# change a source file trivially (or just force rebuild)
docker compose up -d --build        # recreates app services, volume untouched
```

Expected: users, tickets, history from Parts C/D intact; startup migrations ran
(`docker compose logs backend | grep -i alembic` shows the upgrade run).

## Part G — Minimality & secrets audit (SC-006, FR-003, FR-006)

```bash
docker compose config --services            # exactly: backend, db, frontend
docker run --rm --entrypoint pip <backend-image> list 2>/dev/null | grep -Ei 'pytest|mypy'
                                            # expect NO matches
grep -r "$MYSQL_ROOT_PASSWORD" docker-compose.yml backend/Dockerfile frontend/Dockerfile
                                            # expect no literal value committed
```

Also verify image contents: backend image contains `app/`, `alembic/`,
`alembic.ini`, `scripts/` — and no `tests/`; frontend final image contains only
the static build + nginx config, no node.

## Cleanup / reset

```bash
docker compose down -v      # ⚠ destroys all deployment data — documented escape hatch
```
