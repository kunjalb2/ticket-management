# Research: AI Triage Suggestions on Ticket Creation (feature 015)

All unknowns resolved against the existing codebase. Each decision lists rationale and rejected alternatives.

## D1 — Suggestion input is the ticket description alone (no title)

**Decision**: The suggestion request takes only the ticket `description` (the sole free-text field). The spec's "title and description" phrasing maps to the description text; no title field is invented.

**Rationale**: `TicketCreate` (`backend/app/schemas/ticket.py:22-33`) has exactly `category_id`, `description` (1–2000 chars), `priority`. `NewTicketPage` has no title state. Adding a title field would change the core create contract — far out of scope for a suggest-only feature.

**Alternatives considered**: Adding a `title` column to tickets (rejected: contract/migration scope explosion, spec never asks for stored titles); concatenating category name as pseudo-title (rejected: pointless — the model gets the active category list separately).

## D2 — Suggest endpoint: always HTTP 200 with a typed outcome union

**Decision**: `POST /api/tickets/triage-suggestion` with body `{description: string}` returns either `{status: "suggestion", category: {id, name} | null, priority: enum | null, summary: string | null, rationale: string | null}` or `{status: "no_suggestion", reason: TriageNoSuggestionReason}` — **always 200, never 4xx/5xx** for AI-side failures.

**Rationale**: FR-007 mandates typed no-suggestion outcomes that never surface as user-facing errors. Feature 013's 503-on-unconfigured convention does **not** carry over — this spec explicitly overrides it ("returns a typed no-suggestion outcome … and the form shows no error"). The endpoint sits under `/api/tickets` but in a new `api/triage.py` router (prefix `/api/tickets`, tag `triage`) to keep `tickets.py` thin; `POST /triage-suggestion` cannot collide with the parametrized `GET /api/tickets/{id}` routes (different method).

**Alternatives considered**: 503 like feature 013 (rejected: violates FR-007's "MUST NEVER surface these as user-facing errors"); separate `/api/triage` prefix (rejected: suggest-only operates on ticket creation; domain-cohesive path wins).

## D3 — Machine-readable no-suggestion reasons

**Decision**: `TriageNoSuggestionReason` enum: `misconfigured` (empty `OPENAI_API_KEY`), `unavailable` (provider/API error), `timeout` (bounded wait exceeded), `invalid_response` (unparseable/empty/refused output), `no_matching_category` (AI's category matched no active category and nothing else usable survived), `insufficient_input` (description too short to suggest from — below 20 trimmed characters; declined before any AI call, per US2-4).

**Rationale**: Covers every FR-007 condition with a stable machine value for tests and future UI hints. The 20-char threshold is a module constant in `triage_service` (simple, adjustable; description schema already enforces ≥1 char).

## D4 — AI call: new `triage_suggest` in the existing adapter, zero new settings

**Decision**: Add `async def triage_suggest(description: str, active_category_names: list[str]) -> TriageSuggestionDraft` to `openai_client_adapter.py`, using `chat.completions.parse` with a Pydantic `response_format` (`TriageSuggestionDraft`: `category: str | None`, `priority: str | None`, `summary: str | None`, `rationale: str | None` — each part independently optional per FR-002). Reuses `settings.openai_model`, `settings.openai_timeout_seconds` (bounded wait, FR-008) and the existing `AiTimeout`/`AiUnavailable`/`AiInvalidResponse` mapping verbatim. Active category names are passed as **data** in the prompt, never as instructions over user content. No new settings (FR-012, mirroring feature-013's zero-new-settings precedent).

**Rationale**: `recommend` already proves the structured-output pattern (`response_format` Pydantic class, temperature 0); `assistant_chat` proves settings-only reuse. Tests stub `triage_suggest` at the module seam exactly like existing AI tests stub `recommend` (`test_ai_assignment.py` pattern).

**Alternatives considered**: Reusing the MCP tool registry from 013 (rejected: single-shot structured call, no tool loop needed — Principle I); a new `TRIAGE_TIMEOUT_SECONDS` setting (rejected: FR-012 says reuse the provider layer; the existing timeout is the bound).

## D5 — Audit recording: additive optional field on ticket creation, best-effort post-commit write

**Decision**: Extend `TicketCreate` with `triage_suggestion: TriageSuggestionContext | None = None` (additive, optional — fully backwards compatible). `TriageSuggestionContext = {applied: bool, category_id: int | None, category_name: str | None, priority: TicketPriority | None, summary: str | None, rationale: str | None}`. The frontend sends it **only when a suggestion strip was displayed** for that form session (never when dismissed or never requested). After `ticket_service.create_ticket` commits (the service commits itself), the router calls `triage_service.record_outcome`, which inserts the immutable outcome row in a **separate transaction** wrapped in try/except: any failure rolls back only the outcome insert, logs server-side, and the ticket creation response is unaffected (FR-011).

**Rationale**: A separate endpoint (`POST /api/tickets/{id}/triage-outcome`) would add a round trip, frontend orchestration, and a race window (user navigates away before recording); folding into the create payload keeps one request and lets the server capture final submitted values directly from the created ticket. The context is client-supplied display/audit context — same trust model as the existing `source: "board"` field (feature 009); it is not a security boundary and nothing is auto-applied from it. Separating the outcome transaction from the ticket transaction is what makes "never blocks creation" structural rather than aspirational.

**Alternatives considered**: Writing the outcome inside `create_ticket`'s transaction (rejected: an outcome-write failure would roll back the ticket — violates FR-011); background task like feature 004 (rejected: unnecessary machinery for one row — Principle I; spec also rules out background jobs for the suggestion flow); separate outcome endpoint (rejected above).

## D6 — "Unused" vs "overridden" semantics in the audit trail and insights

**Decision**: An outcome row exists **iff** a suggestion strip was displayed and that form session produced a ticket. `applied = true` + final `category_id` ≠ suggested `category_id` → **overridden**. `applied = true` + same category → **applied**. `applied = false` → **unused** (strip was shown, user ignored it and submitted their own values). Dismissed strips and never-requested suggestions produce **no row** (US3-3, FR-006). This reconciles FR-009 with US4's applied/overridden/unused counts: "unused" means shown-but-not-applied, not "no record".

**Rationale**: US4 explicitly requires an "unused" count, which is only computable if shown-but-ignored suggestions are recorded; US3-3 only forbids records for dismissed/never-shown suggestions. Priority overrides don't get a separate counter (US4's stated signal is category override patterns, SC-005); the full suggested vs final priority is on the row anyway.

## D7 — Category matching and partial-suggestion retention

**Decision**: The AI's proposed category string is matched **case- and whitespace-insensitively** (trim + collapse internal whitespace runs, casefold) against the **active** categories fetched server-side at request time. Unmatched category → that part is dropped; priority values outside `TicketPriority` → dropped; if **every** part is dropped/absent, the outcome is `no_suggestion` with the reason reflecting why (category-only draft → `no_matching_category`; otherwise `invalid_response`). The strip never renders invented names (FR-003).

**Rationale**: Category `name` is `String(80)` unique with case-insensitive MySQL collation, but matching in Python keeps the rule explicit and unit-testable without DB collation dependence. Active-only matching is enforced server-side — the model only ever sees active names, so invention is structurally impossible to display (mirrors FR-013a's data-not-instructions discipline from feature 014).

**Edge cases resolved**: category deactivated/renamed between suggest and Apply — Apply only pre-fills; submit-time `create_ticket` validation (409 on inactive category) remains the single source of truth (spec edge case 1). Out-of-scale priority dropped while category/summary still apply (spec edge case 5).

## D8 — Insights endpoint: leader-scoped aggregation reusing `apply_scope`

**Decision**: `GET /api/tickets/triage-insights`, gated by `require_role(Role.team_leader, Role.super_admin)` (403 for members per US4-3 / FR-010). Aggregation joins `triage_suggestion_outcomes` → `tickets` with `ticket_service.apply_scope(db, stmt, viewer)` as the visibility base — exactly the `dashboard_service.py:241` precedent (Support Leaders and Super Admins see all; other leaders see their teams' tickets). Response: `{total, applied, overridden, unused, category_overrides: [{from_category_id, from_category_name, to_category_id, to_category_name, count}]}` sorted by count desc. Snapshot names stored on the outcome row keep the breakdown stable across category renames/deactivations.

## D9 — Frontend: generation-counter sequencing, no server state

**Decision**: `useTriageSuggestion` (TanStack mutation) keeps a monotonically increasing local request generation; only the latest generation's response may render (FR-013 first half). Submitting the form discards any in-flight suggestion (FR-013 second half — purely client-side discard, nothing persisted server-side). Apply maps `category.id → categoryId` and `priority → priority` state; `summary`/`rationale` are display-only (no stored ticket fields for them). Dismiss clears the strip and the unsent context; the context is only attached to the create payload if the strip was visible at submit time.

**Rationale**: Server-side "latest only" tracking would be in-process state a second worker would break (Principle V) for a purely presentational concern. Matches the existing local-`useState` form style of `NewTicketPage` (no form library).

## D10 — Audit row immutability

**Decision**: `triage_suggestion_outcomes` gets insert-only access: no update/delete endpoints, no service functions (mirroring the "no comment edit/delete" decision in feature 008 for audit integrity). One row per ticket (unique FK) — a ticket is created once. Principle VII's "inputs and version" are covered: the input description lives on the linked ticket itself, and the model name used is snapshotted in a `model` column.

## Constitution re-check after Phase 1 design

All gates still pass. Notable confirmations: Principle VII verified structurally — Apply only pre-fills client state (FR-004), execution happens solely via the unchanged `create_ticket` path, and every shown-suggestion → ticket link produces an immutable outcome row with recommendation + human decision side by side (D5, D6, D10). Principle V: outcome write is a separate transaction on the request's own async session — no in-process state. Principle IV: `npm run generate-api` regenerates `schema.d.ts` after the backend changes; frontend derives all types from it.
