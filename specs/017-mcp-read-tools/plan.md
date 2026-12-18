# Implementation Plan: MCP Ticket Tools Server (Read + Create)

**Branch**: `017-mcp-read-tools` | **Date**: 2026-12-18 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/017-mcp-read-tools/spec.md`

## Summary

A standalone MCP server under `backend/mcp_server/` exposes four typed, async tools — `get_ticket`, `search_tickets`, `team_workload` (read-only) and `create_ticket` (the single write) — as a thin protocol skin over the existing domain services (`ticket_service`, `comment_service`, `escalation_service`, `category_service`). It runs on stdio for a personal AI client (Claude Desktop / Claude Code), binds to one configured identity (`MCP_USER_EMAIL`, fail-closed), reuses ticket visibility scoping verbatim, and changes no HTTP endpoint, schema, or migration. The write path goes through `ticket_service.create_ticket` verbatim so history/audit are byte-identical to UI creation; the human confirmation gate is the client's tool-approval prompt (clarified Session 2026-12-18).

## Technical Context

**Language/Version**: Python 3.12 (existing backend venv)

**Primary Dependencies**: `fastmcp>=2` (new — the only new dependency), FastAPI/SQLAlchemy 2.0 async reused from `app/` (NOT a FastAPI surface — no router), Pydantic v2 for tool I/O models

**Storage**: Same MySQL database as the app via `app.core.database.get_session_factory()` — no new tables, no migrations

**Testing**: pytest + pytest-asyncio (auto mode) — tool functions tested directly with the integration-test DB session fixtures (no stdio round-trip in tests)

**Target Platform**: Developer workstation; stdio transport, spawned by the MCP client

**Project Type**: Standalone server process (companion to the existing web service, shares its package/DB)

**Performance Goals**: Search/lookup responses < 2 s at current data volume (SC-002) — single scoped queries, same as the app's list endpoint

**Constraints**: Strictly read-only except `create_ticket`; fail-closed identity; no divergence from app business rules (FR-010); out-of-scope lookups must be indistinguishable from not-found (FR-002 — stricter than the app's 403/404 split, enforced at the tool layer)

**Scale/Scope**: Single user (configured identity), 4 tools, ~5 new modules + 3 test files

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|---|---|---|
| I. Simplicity First | PASS | One new dependency (`fastmcp`) — it IS the feature's purpose; no speculative abstractions (no pending-draft state, no HTTP transport, no multi-user auth) |
| II. Type Safety Everywhere | PASS | Tool params/results are Pydantic v2 models; `mypy --strict` gate extended to cover `mcp_server/`; no hand-written duplicate of service types — tools import `app` models directly |
| III. Test-First Development | PASS | Failing tests per tool (scoped access, fail-closed identity, create parity) precede implementation; regression criterion = UI-identical audit trail for create (SC-003) |
| IV. Clean API Contract | PASS | No HTTP changes; OpenAPI schema untouched; frontend unaffected. The MCP tool contract is a NEW external surface, documented in `contracts/tools.md` |
| V. Async by Default | PASS | All tools async; sessions from the existing async factory; zero migrations (no schema change) |
| VI. Simple Data Flow | PASS | Tool params (Pydantic) → existing services → models → typed result models; no new indirection |
| VII. AI-Assisted Decisions Require Human Override | PASS | Create executes only after the client's human tool-approval; audit/history identical to UI creation via `ticket_service.create_ticket` (human actor = configured identity) |
| VIII/IX (frontend) | N/A | No frontend changes |

**Post-design re-check**: PASS — design adds exactly one public alias in `app/services/escalation_service.py` (`is_stale`, delegating to the existing private helper) and one Settings field (`mcp_user_email`) with `.env.example` + parity-test updates; both are the minimal way to compose (not fork) existing rules (FR-010) and stay env-driven (feature 010 discipline).

## Project Structure

### Documentation (this feature)

```text
specs/017-mcp-read-tools/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/
│   └── tools.md         # MCP tool contract (names, params, results, errors)
└── tasks.md             # Phase 2 output (/speckit-tasks)
```

### Source Code (repository root)

```text
backend/
├── mcp_server/                  # NEW top-level package (sibling of app/)
│   ├── __init__.py
│   ├── __main__.py              # entrypoint: `python -m mcp_server` → stdio
│   ├── server.py                # FastMCP instance + tool registration (thin)
│   ├── identity.py              # MCP_USER_EMAIL → User resolution, fail-closed guard
│   ├── schemas.py               # typed tool params/results (Pydantic v2)
│   └── tools.py                 # tool bodies: services in, schemas out, HTTPException → structured error
├── app/
│   ├── core/config.py           # + mcp_user_email setting (empty default = disabled/fail-closed)
│   └── services/escalation_service.py  # + public is_stale() alias (composes existing rule, no fork)
├── .env.example                 # + MCP_USER_EMAIL documentation
└── tests/
    ├── unit/test_mcp_identity.py        # identity resolution + fail-closed
    ├── unit/test_config.py              # parity: new setting documented
    └── integration/test_mcp_tools.py    # per-tool: scoping, filters, cap, create parity (audit rows), read-only proof
```

**Structure Decision**: A sibling package `backend/mcp_server/` (not inside `app/`) — it shares the app's models/services/DB but must never be importable into the HTTP app or picked up by its router scan; keeping it separate makes the boundary structural. `mypy app mcp_server` extends the type gate; tests live under the existing `backend/tests/` tree mirroring source layout.

## Complexity Tracking

> No constitution violations — table intentionally empty. The `fastmcp` dependency and the two-line touch of `app/` are justified in the Constitution Check above and in research.md D1/D6.
