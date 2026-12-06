# Implementation Constitution Review: Ticket Comment Q&A (feature 008)

**Date**: 2026-11-07 | **Reviewer**: implementation self-check (T040)

| Gate / Principle | Verification | Result |
|---|---|---|
| III — Test-First order | Every story phase wrote failing tests first and verified failure reasons before implementation (T009/T010 ImportError; T018/T019 missing function/field; T026/T027 missing module/routes). Final suites: backend 352 passed (9 known AI-rig baseline failures, unchanged from T001), frontend 188 passed. | ✓ PASS |
| II — Type safety | `mypy app` strict clean (55 files); `tsc --noEmit` clean; all frontend types from regenerated `schema.d.ts` — zero hand-written duplicates (`TicketComment`, `Notification` aliases of generated components). | ✓ PASS |
| IV — Clean API contract | Routers thin (`api/tickets.py` comment endpoints, `api/notifications.py`); no inline role checks — visibility delegated to services; OpenAPI regenerated (dumped from `create_app().openapi()` since the running dev server predates the change) and `schema.d.ts` re-derived three times. Contract deltas (5 new routes + `awaiting_response` + `commented` enum) match `contracts/api.md`; no breaking changes. | ✓ PASS |
| V — Async / migrations | All new endpoints/sessions async; migration 0006 upgrades AND downgrades cleanly (verified against live MySQL after fixing a MySQL FK/index-drop ordering issue in the first downgrade attempt). No in-process state — notifications are DB rows. | ✓ PASS |
| I / VI — Simplicity & data flow | Two flat tables, no threading, no stored awaiting flag (pure derived function); request schema → service → model → response schema per endpoint; zero new dependencies. | ✓ PASS |
| VII — AI decisions | N/A — no AI involvement. | ✓ N/A |
| VIII — Routed views | `/notifications` registered in `routes.tsx` with `<RequireRole>`; component tests assert routed identity + refresh-safe re-render; bell badge is shell chrome, not a view. | ✓ PASS |
| IX — Create/edit flows | Composer lives on the entity detail page (same pattern as existing ticket actions); no inline forms in any list view. | ✓ PASS |
| FR coverage spot-check | FR-002 (comment access ≤ ticket view) by construction via `ticket_service.get_ticket`; FR-009 (immutability) — no update/delete code paths exist; FR-020/021/022 (no self/bystander/unassigned notifications) — unit + integration tested; FR-024 cross-user mark-read → 404 tested. | ✓ PASS |

**Deviations / notes**

- tasks.md T024 (EVENT_LABEL `commented` entry) was pulled forward into US1's phase because
  the exhaustive `Record` type broke `tsc --noEmit` immediately after schema regeneration.
- One test-authored expectation was corrected against the spec during TDD
  (bystander-flagged questions DO produce `question`-type notifications to the creator —
  FR-019/D3); spec wins over the test, not vice versa.
- Interactive quickstart walkthrough (T038) requires the user's dev backend restart
  (the :8000 process predates the feature); API-side coverage of the same scenarios
  exists in `tests/integration/`.
