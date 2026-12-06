# Implementation Plan: AI-Based Ticket Assignment

**Branch**: `004-ai-ticket-assignment` | **Date**: 2026-10-31 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/004-ai-ticket-assignment/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

When a ticket reaches the assignment stage (OPEN, unassigned — direct
creation in a no-approval category or right after approval), the backend
calls the OpenAI API with the ticket's category, description, and the
skill/bio profiles of every active Support Team member, requesting a
structured recommendation (top candidate, confidence 0–1, reasoning, ranked
alternatives) via the SDK's structured-outputs parse on a cheap model
(`gpt-4.1-mini`, configurable). The call runs as a bounded background task
after the create/approve response so ticket creation never waits on the AI;
the response is validated (Pydantic parse + candidate must be an active
Support member) and the ticket is auto-assigned under the same row-locked,
re-validated `assign` discipline as 003, with a new `ai_assigned` history
entry carrying the full recommendation in a new JSON `detail` column. Any
failure — missing key, API error, timeout, unusable response — appends an
`ai_fallback` entry and leaves the ticket OPEN/unassigned in the existing
manual flow. Super Admin / Support Team Leader reassignment (override)
reuses the 003 `reassigned` event untouched, so history always shows the
AI recommendation *and* the human override (Constitution VII; the advisory-
only confirmation step is a recorded spec exception, spec FR-005).
Recommendation details in the history API are serialized only to
super_admin and the Support Team Leader (spec FR-016/FR-017). New
dependency: the official `openai` SDK (async client, structured outputs,
retries).

## Technical Context

**Language/Version**: Python 3.12 (backend), TypeScript 5.x on Node 20+ (frontend) — unchanged from 001–003

**Primary Dependencies**: FastAPI, Pydantic v2, SQLAlchemy 2.0 (async), Alembic, asyncmy, React 18, Vite, Tailwind CSS, TanStack Query v5, openapi-typescript + openapi-fetch — all existing; **one new dependency**: `openai>=1.40` (official SDK, async client, Pydantic structured outputs)

**Storage**: MySQL 8 (via SQLAlchemy 2.0 async + Alembic migration `0004` — alters `ticket_history` only; no new tables)

**Testing**: pytest + pytest-asyncio (backend: unit tests for the recommendation client adapter, response validation, and fallback rules; API integration tests with a stubbed OpenAI client — no live API calls — including the Principle VII override-auditability test); Vitest + React Testing Library (frontend)

**Target Platform**: Web (browsers, evergreen); stateless ASGI backend

**Performance Goals**: Ticket create/approve responses stay under 1s perceived (AI call is off the request path); AI-based assignment lands within 10s of entering the assignment stage (SC-005); fallback state reached within 15s of an AI failure (SC-005)

**Constraints**: AI call bounded by a 10s timeout (settings-tunable); ticket creation MUST NOT block or error on AI failure (FR-013/FR-015); auto-assignment only from OPEN+unassigned, re-validated under `FOR UPDATE` row lock so a concurrent manual assignment always wins cleanly (FR-008, spec edge case); history append-only — no UPDATE/DELETE path for the new `detail` data (FR-011); recommendation details exposed only to super_admin / Support Team Leader (FR-016/FR-017); OpenAI key never committed (settings via environment, constitution boundary rule)

**Scale/Scope**: Internal org tool; one AI call per ticket entering the assignment stage (hundreds–low thousands of tickets). Surface: 0 new endpoints, 1 altered table, 1 migration, 1 new service module (+ client adapter + Pydantic recommendation schema), ~2 edited backend files (config, history schema/serializer), ~2 frontend edits (ticket detail AI panel + fallback badge; history rendering of new event types).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | Gate Question | Status |
|---|-----------|---------------|--------|
| I | Simplicity First | Is every layer/dependency justified by a current requirement? | PASS — one new dependency (`openai` SDK: typed structured outputs + retries would otherwise be hand-rolled over httpx, research D1); one service module + one thin client adapter; recommendation stored as JSON on the existing history table rather than a new table (research D5); no repository pattern, no queue/worker infra — a FastAPI background task suffices at this scale (research D4). |
| II | Type Safety Everywhere | Pydantic v2 schemas + typed models + strict mypy/TS; single source of truth? | PASS — the AI response is parsed into a Pydantic v2 model (`RecommendationResponse`) whose JSON-schema is sent as the strict structured-output schema; history `detail` is a typed Pydantic model serialized to JSON; frontend types regenerated from OpenAPI. `openai` SDK is typed; mypy override entry for it only if its types need it. |
| III | Test-First | Failing-test-first for every FR; integration happy + error path per endpoint? | PASS — unit tests: recommendation parsing/validation, each fallback reason, assignment-under-race; integration tests: AI happy path, each failure mode, visibility filtering of `detail`, and the constitution-mandated test proving the override path is auditable (recommendation + override both present in history after reassignment). All AI behavior stubbed — no live calls, deterministic. |
| IV | Clean API Contract | Frontend talks only through HTTP API; OpenAPI in sync? | PASS — no new endpoints; the existing history endpoint's schema gains an optional `detail` field and new `event_type` values, reflected in the OpenAPI schema and regenerated frontend types. No internal detail (prompt text, SDK, locking) leaks through the contract; `detail` serialization is role-filtered server-side (research D6). |
| V | Async & Scalable | All I/O async; schema change via Alembic; no in-process state? | PASS — async `AsyncOpenAI` client; migration `0004` upgrades and downgrades cleanly; the background task holds no state beyond its own DB session (research D4) — a worker dying mid-task leaves the ticket OPEN/unassigned, which the manual flow already handles (equivalent to an AI outage, FR-013). Assignment mutates MySQL under row lock; horizontal scale is unaffected. |
| VI | Transparent Data Flow | Single readable path? | PASS — router (existing create/approve) → background task → `ai_assignment_service.run_for_ticket` → `openai_client_adapter` (typed Pydantic out) → `ticket_service.assign_ticket_ai` → `Ticket`/`TicketHistory` models → existing history response schema. |
| VII | AI-Assisted Decisions | Advisory-only? Override recorded with the original recommendation? | **PASS with recorded exception** — spec FR-005 records the constitution-sanctioned exception: the recommendation is applied automatically (no pre-assignment confirmation); the human-in-the-loop is the always-available override path (003 `reassigned`) and every recommendation + override is permanently traceable in history (FR-007/FR-010/FR-011). Principle VII's own review requirements are met: (a) override is possible at any time by super_admin/Support Team Leader, (b) auditability is tested explicitly (III). |

**Post-design re-check (Phase 1)**: PASS — data-model.md and contracts/api.md add no
violations: no new table, no new endpoint, `detail` role-filtered at the
service/serializer edge, new enum values are additive, migration is
reversible. The empty-key default (`openai_api_key=""` → AI disabled →
`ai_fallback`) also makes every existing test environment behave exactly as
today unless the AI is explicitly enabled.

## Project Structure

### Documentation (this feature)

```text
specs/004-ai-ticket-assignment/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md        # Phase 1 output (/speckit-plan command)
├── quickstart.md        # Phase 1 output (/speckit-plan command)
├── contracts/           # Phase 1 output (/speckit-plan command)
│   └── api.md           # HTTP API contract deltas (history schema changes)
├── checklists/
│   └── requirements.md  # Spec quality checklist (/speckit-specify output)
└── tasks.md             # Phase 2 output (/speckit-tasks command - NOT created by /speckit-plan)
```

### Source Code (repository root)

```text
backend/
├── alembic/versions/
│   └── 0004_ai_assignment_history.py   # NEW: ticket_history.actor_id nullable,
│                                       #   + enum values ai_assigned/ai_fallback,
│                                       #   + JSON `detail` column (up + down)
├── app/
│   ├── api/
│   │   └── tickets.py                  # EDIT: create/approve enqueue the AI
│   │                                    #   background task; history endpoint
│   │                                    #   role-filters `detail` (research D6)
│   ├── core/
│   │   └── config.py                   # EDIT: openai_api_key / openai_model /
│   │                                    #   openai_timeout_seconds settings
│   ├── models/
│   │   └── ticket_history.py           # EDIT: nullable actor_id, detail JSON
│   │                                    #   column, ai_assigned/ai_fallback enum
│   ├── schemas/
│   │   ├── ticket.py                   # EDIT: TicketHistoryOut + AiRecommendation
│   │   │                               #   detail model (None unless privileged)
│   │   └── ai_recommendation.py        # NEW: RecommendationResponse (AI contract,
│   │                                    #   strict structured-output schema) +
│   │                                    #   persisted detail models
│   └── services/
│       ├── ai_assignment_service.py    # NEW: run_for_ticket — gather profiles,
│       │                               #   call client, validate, auto-assign or
│       │                               #   record fallback (FR-001..FR-015)
│       ├── openai_client_adapter.py    # NEW: thin async adapter around
│       │                               #   chat.completions.parse (research D1/D3)
│       └── ticket_service.py           # EDIT: assign_ticket_ai (actor=None,
│                                       #   detail payload) + _add_history nullable
│                                       #   actor; reuse _lock_ticket/_validate_assignee
├── pyproject.toml                      # EDIT: + openai dependency
└── tests/
    ├── unit/
    │   ├── test_ai_recommendation_schemas.py  # NEW: strict parse, invalid payloads
    │   ├── test_openai_client_adapter.py      # NEW: stubbed SDK — success/timeout/
    │   │                                      #   error/invalid-response mapping
    │   └── test_ai_assignment_service.py      # NEW: validation rules, fallback
    │                                          #   reasons, race with manual assign
    └── integration/
        ├── test_ai_assignment.py       # NEW: SC-001/SC-003 journeys, every failure
        │                               #   mode, detail visibility (FR-016/017)
        └── test_ai_override_audit.py   # NEW: Principle VII — recommendation and
                                        #   override both in history, immutable

frontend/src/features/tickets/
├── hooks.ts                            # EDIT: history types already regenerated;
│                                       #   no new queries (history fetch reused)
└── TicketDetail.tsx                    # EDIT: render ai_assigned/ai_fallback
                                        #   entries + AI recommendation panel
                                        #   (reasoning/confidence) when present

.env.example                            # EDIT: document OPENAI_API_KEY /
                                        #   OPENAI_MODEL / OPENAI_TIMEOUT_SECONDS
```

**Structure Decision**: Mirrors 001–003 exactly — new logic goes in
`app/services` (one feature module + one thin client adapter), schema edge
in `app/schemas`, persistence change is one Alembic migration altering the
existing `ticket_history` table, tests mirror source layout. The frontend
change is confined to the existing `features/tickets` module. No new
top-level structure, no new endpoints.

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

No violations — the table stays empty. The one deliberate deviation
(auto-apply without a confirmation step) is a spec-recorded exception to
Principle VII (FR-005), not a design complexity; its compensating controls
(override path, full audit trail, auditability tests) are requirements, not
added machinery.
