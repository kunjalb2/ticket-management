# Implementation Plan: Ticket Assistant

**Branch**: `013-ticket-assistant` | **Date**: 2026-12-10 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/013-ticket-assistant/spec.md`

## Summary

Add a conversational Ticket Assistant: a full-page, URL-routed chat view (`/assistant`) where a signed-in user asks in natural language about ticket status, finds tickets, reviews notifications, and — only after an explicit in-chat confirmation of exact content — creates tickets and posts comments. The backend runs a bounded tool-calling agent loop over the existing OpenAI SDK configuration (no new settings): the model reads ticket/notification data and drafts writes through MCP-style tools, but **every mutation is executed deterministically by the service layer** — never by the model — through the same `ticket_service`/`comment_service` paths the UI uses, so permissions, audit, and side effects are identical to manual actions. One ongoing conversation per user, stored server-side (hard-deleted on "new conversation").

## Technical Context

**Language/Version**: Python 3.12+ (backend), Node 20+/TypeScript strict (frontend)

**Primary Dependencies**: FastAPI (async), SQLAlchemy 2.0 async, Pydantic v2, OpenAI SDK (`AsyncOpenAI`, reused from feature 004 — tool-calling loop, no new dependency), React + React Router + TanStack Query + Tailwind (frontend)

**Storage**: MySQL 8 — new tables `assistant_messages`, `assistant_pending_actions` (Alembic migration `0008_assistant_conversation.py`)

**Testing**: pytest + pytest-asyncio (unit: `tests/unit/test_assistant_*.py`; integration: `tests/integration/test_assistant_api.py`); vitest component tests (`frontend/src/features/assistant/*.test.tsx`)

**Target Platform**: existing web app (backend :8000, frontend :5173 / Docker :8080)

**Project Type**: web application (existing FastAPI + React monorepo layout)

**Performance Goals**: assistant answers complete within 30 s (SC-001/FR-023); turn budget enforced with `asyncio.timeout`

**Constraints**: reuses `openai_api_key` / `openai_model` / `openai_timeout_seconds` verbatim — **zero new configuration settings** (user directive); rate limit and reasoning-window are module-level constants; empty API key → assistant unavailable (503), rest of app unaffected (FR-019); model output never executes a write directly (FR-013a/FR-014)

**Scale/Scope**: one ongoing conversation per user (hard delete on reset); bounded reasoning window for long threads (FR-024); per-user rate limit (FR-022)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Evidence |
|-----------|--------|----------|
| I. Simplicity First | PASS | No new dependencies (reuses OpenAI SDK); no external MCP server — tools follow the MCP tool-calling convention in-process; one new router + two services + adapter extension |
| II. Type Safety Everywhere | PASS | All new request/response models are Pydantic v2; tool registry and loop are fully typed; mypy strict gate |
| III. Test-First Development | PASS | Failing tests per behavior: unit tests for confirmation state machine, rate limit, injection defense, degradation; integration tests per endpoint (happy + error); component tests for routed view (VIII) |
| IV. Clean API Contract | PASS | 3 new endpoints under `/api/assistant`; frontend types via generated `schema.d.ts` after `npm run generate-api`; assistant writes go through existing services — no business logic in the router or the loop |
| V. Async by Default | PASS | Async endpoint; `AsyncOpenAI` (async SDK); no blocking calls; schema change ships as Alembic migration `0008` with upgrade/downgrade |
| VI. Simple Data Flow | PASS | POST message → `assistant_service` (loop + deterministic confirmation) → existing services → typed response schemas; single readable path |
| VII. AI-Assisted Decisions Require Human Override | PASS | Assistant drafts (AI output) are advisory pending actions; a write happens only on the user's explicit confirmation of the exact content; execution flows through the audited existing services (ticket history, comment audit, notifications identical to manual actions, FR-004) |
| VIII. Routed, Refresh-Safe Pages | PASS | `/assistant` primary route in `routes.tsx`, auth-guarded, refresh-safe (server-stored thread) |
| IX. Dedicated Create/Edit Flows | PASS | No inline forms in list views; ticket/comment "drafting" happens in-chat with explicit summary confirmation, not a form surface |

No violations — no Complexity Tracking entries needed.

## Project Structure

### Documentation (this feature)

```text
specs/013-ticket-assistant/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/
│   └── assistant-api.md # Phase 1 output (endpoint contract)
└── tasks.md             # Phase 2 output (/speckit-tasks — NOT created here)
```

### Source Code (repository root)

```text
backend/
├── alembic/versions/
│   └── 0008_assistant_conversation.py       # assistant_messages + assistant_pending_actions
├── app/
│   ├── api/
│   │   └── assistant.py                     # thin router: GET/POST/DELETE /api/assistant/messages
│   ├── models/
│   │   └── assistant.py                     # AssistantMessage, AssistantPendingAction (typed)
│   ├── schemas/
│   │   └── assistant.py                     # request/response Pydantic models (OpenAPI contract)
│   └── services/
│       ├── assistant_service.py             # turn orchestration: loop bounds, deterministic
│       │                                    #   confirmation state machine, rate limit, degradation
│       ├── assistant_tools.py               # MCP-style tool registry: typed read tools + draft tools
│       │                                    #   wrapping ticket_service / comment_service / notification_service
│       └── openai_client_adapter.py         # EXTENDED: assistant_chat() — only openai import site stays here
└── tests/
    ├── unit/test_assistant_service.py       # confirmation state machine, rate limit, voiding, degradation
    ├── unit/test_assistant_tools.py         # tool registry: scoping, injection-as-data, draft payloads
    └── integration/test_assistant_api.py    # endpoint happy/error paths, permission parity, audit parity

frontend/
└── src/
    ├── routes.tsx                           # add /assistant route (auth-guarded, all roles)
    ├── api/client.ts                        # assistant types derived from generated schema.d.ts
    └── features/assistant/
        ├── AssistantPage.tsx                # routed full-page chat view
        ├── MessageList.tsx                  # chronological thread, working indicator
        ├── Composer.tsx                     # input + send, rate-limit/unavailable states
        ├── PendingActionCard.tsx            # renders the exact draft awaiting confirmation
        ├── useAssistant.ts                  # TanStack Query hooks (list, send, new conversation)
        └── *.test.tsx                       # component tests: routed identity, refresh, states
```

**Structure Decision**: Existing web-app layout (Option 2 shape already in place). The assistant is additive: one new router, two new models, one new schema module, two new services, one function added to the existing OpenAI adapter, one frontend feature directory + route entry. No existing file's behavior changes except `routes.tsx` (new route) and `openai_client_adapter.py` (new function alongside `recommend`).

## Complexity Tracking

> No constitution violations — table intentionally empty.
