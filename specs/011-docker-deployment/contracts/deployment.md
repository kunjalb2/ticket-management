# Contract: Deployment Surface

Feature: 011-docker-deployment | Status: proposed

The deployment's external promises — what an operator may rely on. These are the
interfaces this feature exposes to its users (operators), per the plan's contracts
step.

## Services (exactly three — spec FR-015)

| Service | Image source | Internal port | Published (host) | State |
|---|---|---|---|---|
| `db` | official MySQL 8 image | 3306 | **none** | named volume `db-data` |
| `backend` | built from `backend/Dockerfile` | 8000 | **none** (reachable via frontend proxy) | stateless |
| `frontend` | built from `frontend/Dockerfile` (nginx) | 80 | `${FRONTEND_PORT:-8080}` — the single entry point | stateless |

## Startup order & readiness

1. `db` starts; reports healthy via its healthcheck.
2. `backend` waits for `db` healthy → runs `alembic upgrade head` (bounded retry on
   transient db-init failure, research D3) → starts uvicorn → `GET /api/health`
   returns 200.
3. `frontend` starts independently (static serving needs no backend at boot).

All services restart automatically on unexpected exit (FR-010).

## Operator commands (the promised interface)

| Action | Command shape | Guarantee |
|---|---|---|
| Start | `docker compose up -d --build` (first run / after changes) | full stack usable; browser entry at `http://localhost:${FRONTEND_PORT:-8080}` (SC-002: < 3 min from clean state, dominated by image pulls) |
| Stop | `docker compose down` | clean shutdown, data preserved |
| Destroy data | `docker compose down -v` | removes the volume — the only data-destroying command (documented warning) |
| View health | `docker compose ps` | each service shows healthy/unhealthy truthfully (FR-009) |
| Bootstrap admin | `docker compose exec -e INITIAL_ADMIN_NAME=... -e INITIAL_ADMIN_EMAIL=... -e INITIAL_ADMIN_PASSWORD=... backend python scripts/create_initial_admin.py` (env vars, per the existing script's interface) | initial Super Admin created against the containerized DB (reuses the existing script unchanged) |
| Upgrade | rebuild images → `docker compose up -d` | only changed services recreated; volume untouched; startup migrations apply automatically (FR-014) |
| Override config | host-local `.env` next to `docker-compose.yml` (vars per data-model.md) | behavior changes with zero rebuilds (FR-005); only `MYSQL_ROOT_PASSWORD` is required |

## Same-origin routing contract (frontend ↔ backend)

- Browser talks to **one origin** (the frontend port). nginx serves the SPA with a
  fallback to `index.html` for non-file routes (deep links like `/tickets/123`
  survive refresh — constitution VIII) and proxies `/api/*` to `backend:8000`.
- `VITE_API_BASE_URL` stays empty (its documented same-origin default) — no CORS
  configuration exists anywhere in the deployment.

## Cookie behavior note

`tm_session` cookie scope: the deployment exposes exactly one origin, so the
existing cookie settings work unchanged; `COOKIE_SECURE=true` is documented for
operators once external TLS (out of scope per spec assumptions) is in front.
