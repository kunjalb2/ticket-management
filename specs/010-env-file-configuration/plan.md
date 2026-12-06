# Implementation Plan: Environment File Configuration

**Branch**: `010-env-file-configuration` | **Date**: 2026-12-06 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/010-env-file-configuration/spec.md`

## Summary

Make environment files the single place where environment-specific
configuration lives, for both tiers. Backend: ship a real `.env` workflow on
top of the existing Pydantic Settings surface, add a committed-safe
`.env.testing` that reproduces the test rig's configuration, and remove the
live AI provider credential currently hardcoded as an in-code default.
Frontend: introduce first-class env-file support for its one
environment-specific value (where the API is reached — dev proxy target and
API base URL), with typed access. Update ignore rules so personal `.env`
files are excluded while `.env.example` / `.env.testing` templates are
committed. No API-contract, schema, or behavioral changes.

## Technical Context

**Language/Version**: Python 3.12+ (backend), TypeScript 5 / Node 20+ (frontend)

**Primary Dependencies**: FastAPI + Pydantic Settings v2 (env loading already
built in; `python-dotenv` ships as its dependency), Vite 5 `loadEnv` (built-in,
no new frontend dependency)

**Storage**: MySQL 8 (unchanged; connection targets move to env files)

**Testing**: pytest / pytest-asyncio (backend), vitest (frontend)

**Target Platform**: macOS/Linux local dev; MySQL on localhost:3306

**Project Type**: Web application (FastAPI backend + Vite/React frontend)

**Performance Goals**: N/A — configuration plumbing; startup-time impact nil

**Constraints**: Zero behavioral change when env values equal today's
defaults; no new runtime dependencies; secrets never in source control

**Scale/Scope**: ~6 files touched + 4 new env files/templates + tests

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Simplicity First | ✅ Pass | Uses mechanisms already present (Pydantic Settings `env_file`, Vite `loadEnv`); zero new dependencies, no new abstraction layers. |
| II. Type Safety Everywhere | ✅ Pass | Frontend env access typed via `ImportMetaEnv` declaration; backend settings already typed Pydantic v2. No `any`. |
| III. Test-First (NON-NEGOTIABLE) | ✅ Pass | Tests planned for: credential absent from source, precedence (env var > `.env` > default), malformed value fail-fast, `.env.testing` drives the test rig, empty AI key degrades as "disabled". |
| IV. Clean API Contract | ✅ Pass | No endpoint, schema, or OpenAPI changes; `npm run generate-api` unnecessary. |
| V. Async/Migrations | ✅ Pass | No schema change → no Alembic migration. No blocking I/O added (dotenv parsing at startup only). |
| VI. Simple Data Flow | ✅ Pass | Settings keep their single typed path (`Settings` → services). |
| VII. AI Human Override | ✅ Pass (n/a) | Only the credential's *sourcing* changes; assignment workflow untouched. |
| VIII. Routed Pages / IX. Dedicated Flows | ✅ Pass (n/a) | No frontend views or forms added. |

**Gate evaluation**: No violations. No complexity-tracking entries required.
Post-design re-check (Phase 1): still clean — the design adds files, not
layers.

## Project Structure

### Documentation (this feature)

```text
specs/010-env-file-configuration/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output (setting registry: names, types, defaults, precedence)
├── quickstart.md        # Phase 1 output (validation guide)
├── contracts/           # Phase 1 output (env-file contracts per tier)
│   ├── backend-env.md
│   ├── frontend-env.md
│   └── test-env.md
├── checklists/
│   └── requirements.md  # From /speckit-specify
└── tasks.md             # Phase 2 output (/speckit-tasks — NOT created here)
```

### Source Code (repository root)

```text
backend/
├── .env                          # NEW (local, git-ignored) — real backend values
├── .env.testing                  # NEW (committed) — test rig values, no secrets
├── .env.example                  # UPDATED — full setting registry with comments
├── app/core/config.py            # MODIFIED — remove hardcoded AI credential
├── app/core/config.py (tests→)   # unit tests: tests/unit/test_config.py (NEW/extended)
└── tests/conftest.py             # MODIFIED — load .env.testing before settings

frontend/
├── .env                          # NEW (local, git-ignored) — real frontend values
├── .env.example                  # NEW (committed) — placeholder template
├── vite.config.ts                # MODIFIED — proxy target from loadEnv
├── src/vite-env.d.ts             # MODIFIED — typed ImportMetaEnv (VITE_API_BASE_URL)
└── src/api/client.ts             # MODIFIED — base URL from typed env (default "/api")

.gitignore                        # MODIFIED — negate committed env templates
```

**Structure Decision**: Web-application layout (Option 2). All changes are
configuration-surface files plus the two existing config touchpoints
(`app/core/config.py`, `frontend/src/api/client.ts` + `vite.config.ts`); no
new modules, services, or routes.

## Complexity Tracking

> Empty — no constitution violations to justify.
