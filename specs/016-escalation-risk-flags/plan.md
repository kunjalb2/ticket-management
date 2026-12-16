# Implementation Plan: Escalation Risk Flags

**Branch**: `016-escalation-risk-flags` | **Date**: 2026-12-16 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/016-escalation-risk-flags/spec.md`

## Summary

Leaders see advisory "escalation risk" flags on their dashboard for actionable tickets
(open / in_progress / on_hold) in their scope: tickets that are stale relative to their
priority or carry an unanswered creator question. Detection is fully deterministic
(rule-based, computed at view time from current ticket data — never persisted); the
existing AI provider layer enriches each flag with plain-language phrasing and an
escalation rationale, degrading to template text with a machine-readable reason when
unconfigured/unavailable/timeout/unusable (zero new failure modes, always-HTTP-200
surface). A leader can apply a suggested priority escalation through a new governed
`change_priority` path (explicit confirmation, new `priority_changed` history event,
immutable `escalation_decision_records` audit row holding recommendation + decision +
final value) or dismiss a flag (append-only `escalation_dismissals` with a condition
fingerprint so a fresh occurrence of the same reason can re-surface). No scheduler, no
cached flag state, no automatic ticket mutation — Constitution Principle VII is the
design, not a constraint on it.

## Technical Context

**Language/Version**: Python 3.12 (backend), TypeScript strict + React 18 (frontend)

**Primary Dependencies**: FastAPI, Pydantic v2, SQLAlchemy 2.0 async, Alembic; React
Router, TanStack Query, Vite, Tailwind, @dnd-kit (existing), openai SDK via the single
`openai_client_adapter` seam

**Storage**: MySQL 8 — two new append-only tables (`escalation_dismissals`,
`escalation_decision_records`) + one new `ticket_history.event_type` ENUM value
(`priority_changed`); flags themselves are derived at view time, never stored

**Testing**: pytest + pytest-asyncio (auto mode) unit + httpx ASGITransport integration
(backend); vitest component tests (frontend)

**Target Platform**: existing web app (FastAPI :8000 + Vite/nginx frontend; Docker
compose unchanged)

**Project Type**: web application (existing full-stack repo, feature 016)

**Performance Goals**: flags evaluation adds no perceptible dashboard delay — the flags
payload is a separate endpoint fetched in parallel; AI enrichment bounded by the shared
`openai_timeout_seconds` (default 10 s) and degrades to deterministic output on expiry
(SC-001)

**Constraints**: zero new failure modes on dashboard/ticket operations (SC-003,
FR-011); no ticket field changed without explicit human confirmation (FR-004/005);
Team Member surfaces byte-identical (SC-005 — the flags endpoint is simply never
called for members); AI receives only ticket-own content (FR-014); zero new settings
(reuses `openai_api_key` / `openai_model` / `openai_timeout_seconds` verbatim)

**Scale/Scope**: leader/admin audience only; one ongoing evaluation per dashboard load;
candidate set = scoped actionable tickets, AI enrichment capped at the 20 most severe
candidates per pass (constant), remainder get template text

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Simplicity First | ✅ Pass | View-time derived flags (no flag table, no scheduler, no per-user cache); only two append-only tables. AI role limited to text enrichment with deterministic fallback. |
| II. Type Safety Everywhere | ✅ Pass | All outcomes typed Pydantic v2 unions; frontend types from regenerated `schema.d.ts`; mypy strict + `tsc --noEmit` gates. |
| III. Test-First (NON-NEGOTIABLE) | ✅ Pass | Unit tests for detection/degradation/apply/dismiss logic; integration tests per endpoint (happy + error path); Principle VII test proving applied escalations are auditable; regression-style tests for degradation paths. Tests written before implementation. |
| IV. Clean API Contract | ✅ Pass | New `/api/escalation-flags` router, thin handlers, typed response unions in OpenAPI; frontend consumes via openapi-fetch types only. |
| V. Async by Default | ✅ Pass | Async endpoints/services; schema change ships as Alembic `0010` (up + down), ENUM widening follows migration `0007` precedent; no in-process state (view-time evaluation is worker-safe). |
| VI. Simple Data Flow | ✅ Pass | Request schema → escalation_service → SQLAlchemy models → response schema; no new indirection. |
| VII. AI Decisions Require Human Override | ✅ Pass — **this feature's core** | Advisory-only (FR-004); explicit confirmation gate (FR-005); governed mutation path with human actor (FR-006); immutable audit row with recommendation provenance + decision + final value (FR-007); cancel leaves zero records. Dedicated test proves the override path is auditable. |
| VIII. Routed, Refresh-Safe Pages | ✅ Pass | No new primary view; flags render on the existing routed `/` dashboard. Section state survives refresh (server-derived per load); no URL state needed (read-only advisory surface). |
| IX. Dedicated Create/Edit Flows | ✅ Pass | Escalation confirmation and dismissal use the existing `Modal` primitive — never inline forms in a list view. |

**Post-Phase 1 re-check**: no violations introduced. The only gate-relevant nuance —
the US1 scenario-5 "no-flags" wording vs FR-012's "deterministic signals MUST remain
displayable without any AI call" — is resolved in research D3 in favor of FR-012
(reduced-flags degradation: deterministic flags with template reasons remain visible
when the AI layer is degraded); the spec's own edge-case list explicitly allows
"reduced-flags", so this is a harmonization, not an exception.

## Project Structure

### Documentation (this feature)

```text
specs/016-escalation-risk-flags/
├── plan.md              # This file
├── research.md          # Phase 0 output — decisions D1–D13
├── data-model.md        # Phase 1 output — entities, tables, derived types
├── quickstart.md        # Phase 1 output — end-to-end validation guide
├── contracts/
│   └── escalation-api.md  # Phase 1 output — /api/escalation-flags contract
└── tasks.md             # Phase 2 output (/speckit-tasks — NOT created here)
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── api/
│   │   └── escalation.py            # NEW thin router: GET flags / escalate / dismiss
│   ├── schemas/
│   │   └── escalation.py            # NEW typed outcome unions (flag, apply, dismiss, summary)
│   ├── services/
│   │   ├── escalation_service.py    # NEW detection + enrichment orchestration + apply/dismiss/summary
│   │   ├── ticket_service.py        # EXTEND: change_priority governed mutation (+ auth gate)
│   │   └── openai_client_adapter.py # EXTEND: escalation_enrich + EscalationEnrichmentDraft
│   ├── models/
│   │   ├── escalation.py            # NEW EscalationDismissal, EscalationDecisionRecord
│   │   └── ticket_history.py        # EXTEND: HistoryEventType.priority_changed
│   └── main.py                      # EXTEND: register escalation router
├── alembic/versions/
│   └── 0010_escalation_risk_records.py  # NEW: 2 tables + ticket_history ENUM widen
└── tests/
    ├── unit/
    │   ├── test_escalation_service.py       # detection, thresholds, degradation, fingerprints
    │   └── test_openai_client_adapter.py    # escalate enrichment mapping (extends existing)
    └── integration/
        └── test_escalation_api.py           # GET/escalate/dismiss happy + error paths, audit test

frontend/
├── src/
│   ├── features/
│   │   ├── escalation/
│   │   │   ├── EscalationRiskSection.tsx   # flags list + calm degraded/empty states + summary
│   │   │   ├── EscalationFlagCard.tsx      # one flag: reason, suggestion, actions
│   │   │   ├── EscalationConfirmModal.tsx  # explicit confirmation gate (Modal primitive)
│   │   │   ├── hooks.ts                    # useEscalationFlags / useApplyEscalation / useDismissFlag
│   │   │   └── *.test.tsx                  # co-located component tests
│   │   └── dashboard/
│   │       └── DashboardPage.tsx           # EXTEND: render section for leader/admin + NeedsAttention item
│   └── api/
│       └── schema.d.ts                     # regenerated via npm run generate-api (ONLY contract)
└── (routes unchanged — no new primary view; dashboard is already routed)
```

**Structure Decision**: Follows the established feature layout exactly (015 is the
freshest precedent): new domain-scoped schema/service/router triad on the backend, one
migration, one new frontend feature folder consumed by the existing dashboard page.
The escalation router uses its own `/api/escalation-flags` prefix, so the
triage-before-tickets registration constraint does not apply; it registers alongside
the other routers in `main.py`.

## Complexity Tracking

> No constitution violations — table empty.

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| (none) | — | — |
