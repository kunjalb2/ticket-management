# Implementation Plan: Docker Packaging & Deployment

**Branch**: `develop` (feature work happens on `develop`; no branch hook ran in specify) | **Date**: 2026-12-06 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/011-docker-deployment/spec.md`

## Summary

Package the existing backend and frontend as container images and define a single
three-service deployment (backend API, static frontend server, MySQL 8) that starts
with one command on any machine with a container runtime. Configuration and secrets
stay external (reusing the feature-010 env-driven settings); the backend applies
Alembic migrations on startup and exposes a new health endpoint so the deployment
can order and gate startup; the frontend is served as a same-origin SPA so the
existing empty-`VITE_API_BASE_URL` behavior works unchanged. Nothing about the
application stack, schemas, or API behavior changes — except the one added health
endpoint required by FR-009.

## Technical Context

**Language/Version**: Python 3.12+ (backend), Node 20 (build-time only, frontend), MySQL 8

**Primary Dependencies**: FastAPI + uvicorn + SQLAlchemy 2.0 async + Alembic + Pydantic v2 (backend runtime, already pinned in `backend/pyproject.toml`); React 18 + Vite 5 (frontend build); nginx (container-internal static file server for the built SPA — packaging infrastructure, not a stack substitution, see Constitution Check); official `mysql:8` image for the database service

**Storage**: MySQL 8 in a container with a named persistent volume; no schema changes (existing migration chain `0001`–`0007` runs unchanged)

**Testing**: pytest + pytest-asyncio (health endpoint integration tests, backend); `docker compose config` validation; `npm run test` + `npx tsc --noEmit` (unchanged frontend); scripted end-to-end validation of the running deployment (`scripts/` quickstart, see quickstart.md)

**Target Platform**: Linux containers (any single host with a container runtime: local dev machine or a simple server)

**Project Type**: web application (existing backend/ + frontend/ monorepo) + deployment packaging

**Performance Goals**: no new performance requirements; SC-002 (stack up in <3 min from clean state, dominated by image pulls) is the only startup-time target

**Constraints**: minimal images (runtime deps only — no pytest/mypy/dev tooling inside images); no secrets in repo or images; exactly three services (spec FR-015); TLS termination out of scope (plain ports)

**Scale/Scope**: single-host deployment; ~6 new files (2 Dockerfiles, 1 compose file, 1 nginx config, health endpoint + tests, docs); ~1 new API endpoint (health)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | Status | Notes |
|---|-----------|--------|-------|
| I | Simplicity First | ✅ PASS | Exactly three services, no registry/CI/monitoring (FR-015, spec assumptions). nginx is one static-file server with one config file — simpler than every alternative (see research.md D1). |
| II | Type Safety Everywhere | ✅ PASS | Health endpoint uses a typed Pydantic response model (single source of the OpenAPI contract); `schema.d.ts` regenerated after endpoint change per CLAUDE.md workflow. |
| III | Test-First Development | ✅ PASS | Health endpoint: failing pytest integration tests written first (happy path + error path per workflow gates). Deployment artifacts: validation-first — `docker compose config` check plus the quickstart.md end-to-end scenario acts as the acceptance test, executed before declaring the feature done. |
| IV | Clean API Contract | ✅ PASS | The one API change (health endpoint) goes through Pydantic schemas → OpenAPI → generated frontend types. No frontend behavior depends on it; no bypassing of the API. |
| V | Async by Default | ✅ PASS | Health endpoint is a plain async FastAPI handler. No schema change → no migration (gate 3 trivially satisfied). No in-process state added. |
| VI | Simple Data Flow | ✅ PASS | Startup order is a single readable path: db health → `alembic upgrade head` → uvicorn serve → health endpoint signals ready. |
| VII | AI Override | ✅ PASS (N/A) | AI flow unchanged; empty `OPENAI_API_KEY` degraded mode preserved via external env passthrough. |
| VIII | Routed Pages | ✅ PASS (N/A) | No new views. The SPA fallback in the static server actively *supports* refresh-safe routing (deep links like `/tickets/123` resolve after refresh). |
| IX | Dedicated Flows | ✅ PASS (N/A) | No UI changes. |

**Stack note**: nginx does not appear in the constitution's Technology Stack
Requirements. It is *packaging infrastructure for the build output*, not a
substitution of any fixed stack element (React/Vite/Tailwind/Router/TanStack are
all untouched; the frontend still builds with Vite exactly as before). Serving
`dist/` requires *some* static server; nginx is the smallest standard one that
also provides SPA fallback + same-origin `/api` proxying without code changes.
Recorded here as the required justification under Governance; revisit if the
constitution is amended to cover deployment infrastructure.

**Post-design re-check (Phase 1)**: ✅ PASS — design adds one endpoint, zero schema
changes, zero new application dependencies; all gates remain satisfiable.

## Project Structure

### Documentation (this feature)

```text
specs/011-docker-deployment/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output (runbook + acceptance validation)
├── contracts/           # Phase 1 output
│   ├── health-endpoint.md
│   └── deployment.md
└── tasks.md             # Phase 2 output (/speckit-tasks — NOT created here)
```

### Source Code (repository root)

```text
docker-compose.yml          # Three-service deployment definition (NEW)
backend/
├── Dockerfile              # Runtime-deps-only backend image (NEW)
├── app/
│   ├── main.py             # + health router include (MODIFIED, 1 line)
│   ├── api/health.py       # GET /api/health (NEW)
│   └── schemas/health.py   # HealthResponse Pydantic model (NEW)
├── tests/integration/
│   └── test_health.py      # Health endpoint tests, written FIRST (NEW)
└── scripts/create_initial_admin.py   # existing; shipped in image for bootstrap

frontend/
├── Dockerfile              # Multi-stage: node build → nginx serve (NEW)
└── nginx.conf              # SPA fallback + /api same-origin proxy (NEW)

backend/.env.example        # unchanged (docs reference only)
frontend/.env.example       # unchanged
```

**Structure Decision**: Deployment definitions live at the repository root and inside
each app directory (`backend/Dockerfile`, `frontend/Dockerfile`) so each image's build
context is exactly its own directory — nothing from the other app can leak into a
build, and `docker build` works per-app without the whole repo as context. The single
root-level `docker-compose.yml` is the only orchestration surface, matching FR-015's
"minimal" constraint. No changes to `src/` layouts, no new packages.

## Complexity Tracking

> No constitution violations to justify. The one stack-adjacent note (nginx) is
> recorded in the Constitution Check section above rather than here, since it is
> packaging infrastructure, not a substitution requiring an amendment.
