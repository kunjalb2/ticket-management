# Implementation Plan: Assistant Smart Drafting & UI Polish

**Branch**: `014-assistant-smart-drafting` | **Date**: 2026-12-10 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/014-assistant-smart-drafting/spec.md`

## Summary

Make the Ticket Assistant reach a ready-to-confirm draft in one turn ("one valid prompt is enough") instead of interrogating the user for category and priority, and modernize the assistant page UI (bubbles, timestamps, working indicator, auto-scroll, rich confirmation cards with one-click Confirm/Cancel). Technical approach: **the root cause is in the feature-013 prompt/tool layer, not the pipeline** — the `propose_ticket` tool description orders the model to ask when details are "not known", and no tool exposes the category list, so the model is structurally forced to ask for category and priority. The fix is (a) a new `list_categories` **read** tool so the model can ground category matching against real active categories, (b) rewritten system-prompt/tool guidance that mandates inference (work-blocking → critical) and forbids avoidable questions, (c) a deterministic cancellation reply set so one-click Cancel never involves the model, and (d) a frontend uplift of `AssistantPage`/`MessageList`/`PendingActionCard` using the existing design system. **Zero OpenAPI contract changes, zero new settings, zero migrations** — the confirmation gate, permission parity, rate limit, and turn budget are untouched.

## Technical Context

**Language/Version**: Python 3.12+ (backend), TypeScript 5 / Node 20+ (frontend)

**Primary Dependencies**: FastAPI, Pydantic v2, SQLAlchemy 2.0 async, `openai` (via `openai_client_adapter` — the only import site); React 18, Vite, Tailwind, TanStack Query, React Router

**Storage**: MySQL 8 (no schema changes — feature reuses `assistant_messages` / `assistant_pending_actions` from migration `0008`)

**Testing**: pytest + pytest-asyncio (backend), vitest + Testing Library (frontend); mypy strict + `tsc --noEmit` gates

**Target Platform**: Web app (backend on :8000, Vite/nginx frontend; Docker parity per feature 011)

**Project Type**: Web application (existing FastAPI + React monorepo)

**Performance Goals**: Turn completion within the existing 30 s budget (unchanged); one extra lightweight read tool call per drafting turn at most

**Constraints**: Zero new configuration settings (feature-013 directive carried forward — inference rules are in-code product constants/prompt, not env config); AI actions stay advisory-only with human confirmation (Constitution VII); no OpenAPI schema change (Constitution IV — contract untouched)

**Scale/Scope**: One backend service module (`assistant_service.py`), one tool registry (`assistant_tools.py`), three frontend components + one hook file touched; no new routes, no new DB tables

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Gate | Status | Notes |
|------|--------|-------|
| I. Simplicity First | ✅ PASS | No new abstraction layers: prompt text, one read tool delegating to the existing `category_service.list_categories`, and a frozenset constant. UI reuses existing design-system components. No new dependencies. |
| II. Type Safety Everywhere | ✅ PASS | New tool returns typed JSON via existing patterns; `TicketDraftPayload`/`CommentDraftPayload` reused unchanged; no `any`; mypy strict + `tsc --noEmit` gates apply. |
| III. Test-First Development | ✅ PASS | Failing tests planned before implementation for: inference guidance (tool descriptions return draft without asking), `list_categories` tool, deterministic cancel, cancellation voids pending action, confirmation-card field display, one-click Confirm/Cancel behavior. Regression test reproduces the filed bug (single prompt → draft, no category/priority question). |
| IV. Clean API Contract | ✅ PASS | **No endpoint, schema, or OpenAPI change.** Pending-action responses reused as-is; the confirmation card resolves the category *name* for display from the existing categories query (display-only, not a second contract). |
| V. Async by Default | ✅ PASS | New tool is async and delegates to the async `category_service`; no migrations (no schema change). |
| VI. Simple Data Flow | ✅ PASS | Inference happens in the existing turn pipeline (model reasoning over tools); drafts still flow through `propose_*` → pending action → `ticket_service`/`comment_service` on confirm. |
| VII. AI Decisions Require Human Override | ✅ PASS | Inferred category/priority land only in a **draft**; the confirmation step is the human-in-the-loop override (correct any field before write). Writes remain deterministic, never model-executed. The draft (the AI "recommendation") is shown verbatim before confirmation, satisfying auditability-in-conversation. |
| VIII. Routed, Refresh-Safe Pages | ✅ PASS | `/assistant` route unchanged; conversation remains server-stored and refresh-safe. UI changes are within the existing routed view. |
| IX. Dedicated Create/Edit Flows | ✅ N/A | No create/edit forms added; confirmation card is a conversation artifact, not a list-inline form. |
| Quality gate 4 (contract verified) | ✅ PASS | `/openapi.json` unchanged → no `npm run generate-api` needed; verified by a contract-parity check during implementation. |
| Quality gate 6 (routing/form review) | ✅ PASS | No new primary views; `/assistant` stays URL-routed and refresh-safe (existing tests keep covering it). |

**Post-design re-check (Phase 1)**: all gates still pass. No violations recorded → Complexity Tracking table not needed.

## Project Structure

### Documentation (this feature)

```text
specs/014-assistant-smart-drafting/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/
│   └── assistant-tools.md  # Tool-surface contract (model↔server); HTTP API unchanged
└── tasks.md             # Phase 2 output (/speckit-tasks — NOT created here)
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── services/
│   │   ├── assistant_service.py      # MODIFY: system prompt (inference rules),
│   │   │                             # CANCELLATION_REPLIES deterministic void
│   │   └── assistant_tools.py        # MODIFY: new `list_categories` read tool;
│   │                                 # rewritten propose_* tool descriptions
│   └── schemas/assistant.py          # UNCHANGED (no contract change)
└── tests/
    ├── unit/
    │   ├── test_assistant_service.py # MODIFY: prompt rules, cancel path
    │   └── test_assistant_tools.py   # MODIFY: list_categories, propose guidance
    └── integration/
        └── test_assistant_api.py     # MODIFY: one-turn draft regression tests

frontend/
└── src/features/assistant/
    ├── AssistantPage.tsx             # MODIFY: layout, header, empty state, auto-scroll wiring
    ├── AssistantPage.test.tsx        # MODIFY: empty state, timestamps, auto-scroll
    ├── MessageList.tsx               # MODIFY: bubbles + timestamps + empty-state suggestions
    ├── PendingActionCard.tsx         # MODIFY: full-field card + Confirm/Cancel buttons
    ├── PendingActionCard.test.tsx    # NEW: field display, button behavior
    └── useAssistant.ts               # UNCHANGED (existing mutations reused)
```

**Structure Decision**: Existing web-application layout; all changes land in the feature-013 assistant surfaces listed above. No new files on the backend; one new frontend test file co-located with its component (constitution: test layout mirrors source layout).
