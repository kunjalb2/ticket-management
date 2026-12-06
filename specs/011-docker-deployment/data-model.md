# Data Model: Docker Packaging & Deployment

Feature: 011-docker-deployment | Date: 2026-12-06

**No database schema changes.** The existing Alembic chain (`0001`–`0007`) runs
unchanged inside the container. This document models the deployment's own
configuration/state entities.

## Entities

### Deployment Artifact

A portable, self-contained image for one system component.

| Artifact | Contents | Explicitly excluded | Build input |
|---|---|---|---|
| Backend image | python:3.12-slim + runtime deps from `backend/pyproject.toml` `[project] dependencies`; `app/`, `alembic/`, `alembic.ini`, `scripts/` | dev dependency group (pytest, httpx, mypy), all env files (`.env` is git-ignored and excluded via `.dockerignore`), tests | `backend/` context |
| Frontend image | nginx (alpine) + `dist/` static build + `nginx.conf` | node runtime, npm cache, devDependencies, all env files | `frontend/` context |

Validation rules (from spec FR-003, FR-006): image contains no dev tooling, no
secret values, no environment-specific baked settings; built via
`docker build` with no arguments that carry secret material (only public build
args, i.e. `VITE_API_BASE_URL` which stays empty/default in this design — see
contracts/deployment.md).

### Deployment Configuration

External settings supplied at run time. Mapping (compose env var → existing
Settings field, feature 010 precedence reused verbatim):

| Env var | Existing setting | Default in compose | Notes |
|---|---|---|---|
| `DATABASE_URL` | `Settings.database_url` | composed from `MYSQL_ROOT_PASSWORD` inside compose (`mysql+asyncmy://root:${MYSQL_ROOT_PASSWORD}@db:3306/ticket_management`) | host is the `db` service name, not localhost |
| `MYSQL_ROOT_PASSWORD` | (mysql image) | **no committed default — required** | the one mandatory operator input for local use |
| `OPENAI_API_KEY` | `Settings.openai_api_key` | empty (`${OPENAI_API_KEY:-}`) | empty = documented `ai_fallback` degraded mode |
| `OPENAI_MODEL` | `Settings.openai_model` | `gpt-4.1-mini` | |
| `SESSION_TTL_DAYS` | `Settings.session_ttl_days` | `7` | |
| `LOCKOUT_THRESHOLD` / `LOCKOUT_WINDOW_MINUTES` | same-named | `5` / `15` | |
| `COOKIE_SECURE` | `Settings.cookie_secure` | `false` | set `true` only behind external TLS |
| `SKILL_TAG_MAX` | `Settings.skill_tag_max` | `20` | |

Rules: overrides go in a host-local `.env` next to `docker-compose.yml` (compose's
native mechanism — same mental model as the project's existing `.env` convention);
committed files contain interpolation syntax only, never values (FR-006);
`TEST_DATABASE_URL` is deliberately **not** part of the deployment (test rig only).

### Persistent Data Volume

| Attribute | Value |
|---|---|
| Mount | named volume `db-data` → MySQL data directory |
| Lifecycle | survives `docker compose down` (without `-v`), image rebuilds, and app upgrades (FR-004, FR-014) |
| Owner | the `db` service only — both app containers are stateless (sessions live in the DB; AI tasks write results to DB history) |
| Destruction | `docker compose down -v` is the single documented data-destroying command (quickstart warns) |

### Health Signal (new contract surface)

| Component | Signal | Truth condition |
|---|---|---|
| db | `mysqladmin ping` healthcheck | server accepts admin pings |
| backend | `GET /api/health` → 200 (see contracts/health-endpoint.md) + container process check | process up, config validated (`get_settings()` ran at app creation), server accepting requests |
| frontend | static server process / serving `index.html` | nginx running with a valid config |

State transitions (stack lifecycle): stopped → starting (db first, gated by db
health; backend runs migrations then binds; frontend independent) → running
(all three healthy) → restarting (any component exits unexpectedly — auto-restart,
FR-010) → stopped (documented `down` command, clean shutdown, no data loss).
