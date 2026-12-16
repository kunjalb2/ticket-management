# Implementation Plan: AI Triage Suggestions on Ticket Creation

**Branch**: `015-ai-triage-suggestions` | **Date**: 2026-12-15 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/015-ai-triage-suggestions/spec.md`

## Summary

Add an on-demand AI triage suggestion to the ticket creation form: the user clicks "Suggest fields", the backend sends the ticket **description** (the system's sole free-text field — tickets have no title; see research D1) to the existing configurable AI provider layer, and returns a typed suggestion (category matched strictly against active categories, optional priority, one-line summary, brief rationale) or a typed no-suggestion outcome with a machine-readable reason. Apply only pre-fills form fields (never submits); Dismiss leaves the form untouched. When a displayed suggestion leads to a created ticket, an immutable `triage_suggestion_outcomes` audit row records the original recommendation, whether it was applied, and the final submitted values — satisfying Constitution Principle VII. Leaders and Super Admins get a read-only, role-scoped insights endpoint (applied / overridden / unused counts + most-frequent category override pairs) built entirely on that audit trail. Every AI failure mode degrades to a calm no-suggestion state; ticket creation is never blocked, delayed, or failed by the suggestion mechanism.

## Technical Context

**Language/Version**: Python 3.12+ (backend), Node 20+ / TypeScript strict (frontend)

**Primary Dependencies**: FastAPI (async), Pydantic v2 (schemas + settings), SQLAlchemy 2.0 async, Alembic, `openai` SDK via `openai_client_adapter` (sole import site), React 18 + Vite + Tailwind, React Router, TanStack Query + openapi-fetch (types from generated `schema.d.ts`)

**Storage**: MySQL 8 (new table `triage_suggestion_outcomes`; migration `0009_triage_suggestion_outcomes.py`)

**Testing**: pytest + pytest-asyncio (auto mode) backend; vitest + Testing Library frontend; httpx `ASGITransport` integration tests

**Target Platform**: Web app served via Docker (nginx + FastAPI + MySQL); dev on localhost :5173 → :8000

**Project Type**: Web application (existing `backend/` + `frontend/` monorepo)

**Performance Goals**: Suggestion request completes within the existing AI timeout bound (SC-001: ≤5 s under normal conditions; bounded wait degrades to no-suggestion, never hangs the form)

**Constraints**: Suggest-only (zero server-side writes on suggest/apply); ticket creation success rate unaffected by AI health (SC-004); no new AI settings (reuse feature-004 provider config, mirroring feature-013 precedent); only title + description text leaves the system (FR-014)

**Scale/Scope**: One new backend endpoint pair (suggest + insights) plus an extension to ticket creation; one new table; one new frontend surface on the existing `NewTicketPage` (no new route — creation already has a dedicated route per Principle IX)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Simplicity First | ✅ Pass | Reuses the feature-004 provider layer, feature-013 degradation philosophy, and existing UI primitives; one new table, one new service, no new settings, no background job for the suggestion (spec assumption). |
| II. Type Safety Everywhere | ✅ Pass | New Pydantic v2 request/response schemas; SQLAlchemy 2.0 typed model; mypy strict; frontend types derived from regenerated `schema.d.ts` — no hand-written duplicates. |
| III. Test-First Development | ✅ Pass | Planned per-behavior: unit tests for category matching/degradation/outcome recording, integration tests for all three endpoints (happy + error paths), frontend component tests for strip apply/dismiss. Regression-style degradation tests per FR-007. |
| IV. Clean API Contract | ✅ Pass | All new behavior via OpenAPI-documented endpoints; `npm run generate-api` after backend restart; no business logic in routers or duplicated client-side. |
| V. Async by Default | ✅ Pass | Async endpoints, async SQLAlchemy sessions; schema change ships as Alembic migration `0009`; no in-process state (latest-suggestion-only is frontend request sequencing). |
| VI. Simple, Transparent Data Flow | ✅ Pass | Single path per flow: schema → `triage_service` → adapter/model → response schema; audit outcome write is a straightforward typed service call off the ticket-creation path. |
| VII. AI-Assisted Decisions Require Human Override | ✅ Pass (core of the feature) | Suggestion is advisory-only with mandatory human Apply + editable fields before submit (FR-004/FR-005); every shown-then-created suggestion recorded immutably with original recommendation + human outcome + final values (FR-009); override-auditability tests required by the workflow gates. |
| VIII. Routed, Refresh-Safe Pages | ✅ Pass | No new primary view: the strip lives on the already-routed `/tickets/new` dedicated creation route. |
| IX. Dedicated Create/Edit Flows | ✅ Pass | Feature enhances the existing dedicated `/tickets/new` route; no inline forms added to list views. |

**Gate result: PASS** — no violations; no Complexity Tracking entries required. Post-Phase-1 re-check: confirmed — see the closing section of [research.md](./research.md) (Principle VII verified structurally: apply-only-prefills + immutable outcome rows with recommendation and human decision side by side; Principle V: no in-process state; Principle IV: types regenerate from OpenAPI).

## Project Structure

### Documentation (this feature)

```text
specs/015-ai-triage-suggestions/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output (API contract sketches)
└── tasks.md             # Phase 2 output (/speckit-tasks — NOT created here)
```

### Source Code (repository layout touched by this feature)

```text
backend/
├── alembic/versions/0009_triage_suggestion_outcomes.py   # new migration (down_revision="0008")
├── app/
│   ├── api/triage.py                                     # new router: POST /triage-suggestion + GET /triage-insights (prefix /api/tickets)
│   ├── api/tickets.py                                    # create route: +best-effort outcome recording call
│   ├── models/triage_suggestion_outcome.py               # new immutable model
│   ├── schemas/triage.py                                 # new request/response schemas (+TicketCreate additive field)
│   ├── services/triage_service.py                        # new: suggest + outcome recording + leader-scoped insights
│   └── services/openai_client_adapter.py                 # +triage_suggest typed structured-output call
└── tests/
    ├── unit/test_triage_service.py                       # new
    └── integration/test_triage_suggestions.py            # new

frontend/src/
├── features/tickets/NewTicketPage.tsx                    # +Suggest fields button + strip
├── features/tickets/TriageSuggestionStrip.tsx            # new component + co-located test
├── features/tickets/useTriageSuggestion.ts               # new TanStack mutation hook
└── api/client.ts + schema.d.ts                           # regenerated from OpenAPI
```

**Structure Decision**: Existing web-app monorepo layout (Option 2 of the template, already the project's real structure). No new top-level directories; feature follows the established `api/ → services/ → models/` backend layering and `features/tickets/` frontend domain scoping.

## Complexity Tracking

> Empty — Constitution Check passed with no violations requiring justification.
