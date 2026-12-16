# Phase 0 Research: Escalation Risk Flags

Feature: 016-escalation-risk-flags · Date: 2026-12-16

All codebase facts below were verified against `backend/app/` and
`frontend/src/` on 2026-12-16. No NEEDS CLARIFICATION items remain — the spec's
checklist confirmed zero open questions; the decisions here resolve *design*
choices the spec deliberately left to planning.

---

## D1 — Evaluation happens on view; no scheduler, no persisted flag state

**Decision**: Flags are computed inside `GET /api/escalation-flags` per request,
from current ticket data. Nothing about a *flag* is stored.

**Rationale**: The spec's Assumptions pin v1 to on-view evaluation ("no
scheduler or background job… evaluation state is derived from current ticket
data (FR-013), not cached per user"). FR-013 additionally *requires* that a
resolved condition clears its flag without manual action — which falls out of
derivation for free, whereas a persisted-flag design would need invalidation
logic. Edge case "leader's team membership changes → no per-user cached lists"
also rules out caching.

**Alternatives considered**:
- *Persisted `escalation_flags` table with lifecycle column* — rejected: needs a
  background evaluator, staleness/TTL rules, and per-scope cache invalidation;
  violates Principle I and the spec assumption.
- *Scheduled nightly batch* — rejected by spec assumption; also breaks FR-013's
  "clears without manual dismissal" freshness guarantee.

## D2 — Detection is deterministic; the AI layer enriches, never decides

**Decision**: Candidate detection and all gating rules are pure deterministic
code (age thresholds, unanswered-question check, priority ladder, severity
ordering). The AI call's *only* role is per-flag text enrichment: plain-language
reason phrasing and the escalation rationale. Every AI-produced value is
server-validated and independently droppable; deterministic fallback text is
always available.

**Rationale**: FR-012 mandates deterministic signals "computable **and
displayable** without any AI call" — detection therefore cannot depend on the
provider. The spec input still requires the feature be "AI-assisted" and reuse
the provider layer, so AI owns the parts it is actually good at (phrasing,
rationale). This mirrors the 015 discipline (server re-validates every draft
part; unmatched parts dropped, never displayed) and keeps SC-003 trivially
true: the flags endpoint never fails because of the provider.

**Alternatives considered**:
- *AI decides severity/primary-reason ordering* — rejected: ordering must be
  stable and auditable (FR-007 provenance); letting the model reorder would
  make identical data produce different audits across calls.
- *No AI at all (pure rules)* — rejected: contradicts the spec input
  ("AI-assisted… reuses the existing AI provider layer").

## D3 — Degradation semantics: "reduced-flags", not "no-flags"

**Decision**: When the provider is unconfigured (`misconfigured`), unreachable
(`unavailable`), timed out (`timeout`), or returns unusable output
(`invalid_response`), the GET response is still HTTP 200 with the
deterministic flags, template reason text, and a top-level typed marker
`evaluation: { layer: "rule_based", reason: <machine-readable> }`. The AI-
enriched phrasing/rationale is what disappears. The frontend renders this as a
calm note inside the section — never an error banner (FR-011).

**Rationale**: US1 scenario 5 says "calm no-flags state", but FR-012 says
deterministic signals MUST remain *displayable* without any AI call — hiding
all flags when the key is empty would make display conditional on an AI call.
The spec's own edge-case wording ("calm no-flags **(or reduced-flags)** state")
resolves the conflict, and FR-011's "machine-readable, non-user-facing reason"
matches the marker design. US1 scenario 5's testable core — no error banner,
other sections unaffected — holds under reduced-flags.

**Alternatives considered**:
- *Hide the whole section on degradation* — rejected: violates FR-012; also
  hides real staleness risks exactly when ops attention is needed.
- *Dedicated `unavailable` outcome shape (like 015's `no_suggestion` union)* —
  partially adopted: the machine-readable reasons are the same Literal set, but
  they ride along with the (still valid) deterministic flags instead of
  replacing them.

## D4 — Staleness signal: age-in-current-state from ticket history

**Decision**: For each actionable ticket compute:
- `entered_status_at` = `created_at` of the latest `TicketHistory.status_changed`
  event whose `to_status` == current status, else `ticket.created_at`;
- `last_activity_at` = max(`created_at`) over the ticket's history rows, else
  `ticket.created_at`;
- stale iff `now − last_activity_at ≥ STALENESS_THRESHOLD_DAYS[priority]`.

Thresholds (module constants in `escalation_service.py`, documented, not
settings — the spec fixes fine-tuning as out of scope):
`critical=2, high=5, medium=10, low=14` days. Higher priority ⇒ shorter
tolerance, per spec assumption.

**Rationale**: FR-001 names "(a) age-in-current-state relative to the ticket's
priority". `Ticket` has no per-status timestamp column (verified — only
`TimestampMixin.created_at/updated_at`, and `updated_at` moves on any row
edit, so it measures noise, not state age). The recoverable truth is the
history table; `dashboard_service._avg_completion_by_member` already reads
status timing from history events, so the access pattern has precedent. The
edge case "escalated yesterday → not immediately re-flagged" is satisfied
naturally: the fresh `status_changed`/`priority_changed` event resets
`last_activity_at`, and a status change also resets `entered_status_at`.

**Alternatives considered**:
- *Add `status_changed_at` column to tickets* — rejected: schema change +
  backfill + every writer must maintain it, for data already in history
  (Principle I).
- *Use `ticket.updated_at`* — rejected: it advances on assignee/priority edits
  unrelated to the current status and has no per-status semantics.

## D5 — Unanswered-question signal: reuse `awaiting_response_map`

**Decision**: Use `comment_service.awaiting_response_map(db, tickets)` (the
batched, non-N+1 variant, feature-008/009 precedent) to get
`{ticket_id: bool}`; a creator-question flag fires when True. The fingerprint
(see D9) for this reason is the id of the unanswered question comment.

**Rationale**: FR-001(b) is exactly the existing `awaiting_response` semantics
(respondent = assignee when creator asked, else creator; only the respondent's
later comment clears it) — reimplementing it would drift. The batched map is
the established list-context pattern.

**Alternatives considered**: none worth recording; reuse is mandatory by
consistency with FR-013 ("question answered → flag clears"), which the shared
pure function already guarantees.

## D6 — Primary reason selection: deterministic severity order

**Decision**: When several conditions apply, the ticket appears once with the
primary reason chosen deterministically: `unanswered_question` > `staleness`.
The AI cannot reorder. Rationale: an unanswered human is blocking a specific
person; staleness is a general aging signal.

**Rationale**: Edge case requires "the most severe/primary reason shown… not
duplicated per reason"; D2 ruled out model-driven ordering for auditability.

**Alternatives considered**: *model-ranked severity* — rejected (see D2).

## D7 — Priority suggestion: deterministic one-step ladder, gated at critical

**Decision**: A flag carries `suggested_priority` iff current priority is
below `critical`; the suggestion is exactly one ladder step up
(`low→medium, medium→high, high→critical`). AI-proposed rationale text is
attached when enrichment succeeded; the value itself never comes from the
model. At `critical`, no suggestion is attached — the flag is "pay attention"
only (US2 scenario 4 / edge case).

**Rationale**: Keeps US2's one-click escalation meaningful and fully
deterministic (audit integrity), while still letting AI explain *why*.
Server-side validation for the apply endpoint re-checks
`suggested_priority > current priority` on the ladder, so a stale client echo
cannot downgrade or skip steps.

**Alternatives considered**:
- *Model chooses target priority* — rejected: FR-007 requires the
  recommendation be fully traceable; a deterministic ladder makes the
  recommendation reproducible from the record alone.
- *Two-step jumps for severe staleness* — rejected: speculative (YAGNI).

## D8 — Applied escalation: new governed path + new history event type

**Decision**: Add `ticket_service.change_priority(db, ticket_id, actor, data)`
— locks the ticket (`SELECT … FOR UPDATE` via the existing `_lock_ticket`),
authorizes (leader/admin per ticket scope, D11), verifies the ticket is
actionable and the target priority is a strict ladder step up from current,
sets `ticket.priority`, appends a `priority_changed` history event (new
`HistoryEventType` value, actor = the human leader) with
`detail = {previous_priority, new_priority, recommendation…}`, inserts the
`escalation_decision_records` audit row, and commits — all in the one locked
transaction. Concurrent second apply → normal 409 conflict outcome (edge case:
"one escalation applies, the other receives a normal conflict outcome").

`priority_changed` requires widening the native MySQL `ticket_history.event_type`
ENUM in migration `0010`, following the exact precedent of `0007`
(notification `status_changed` ENUM widen). `"priority_changed"` (16 chars)
fits the column's 20-char width.

**Rationale**: FR-006 demands the governed change path with human actor.
Today there is **no** priority mutation anywhere (verified — priority is only
set at `create_ticket`), so this is the first, and it follows the
`_decide`/`change_status` template exactly: lock → gate → validate → mutate →
history → commit.

**Alternatives considered**:
- *Reuse `detail`-only status events or a generic "updated" event* — rejected:
  `HistoryEventType` is an exhaustive typed enum; a fake event type breaks
  audit queries and typed consumers.
- *Generic `PATCH /api/tickets/{id}` endpoint* — rejected: would create an
  unscoped mutation surface violating FR-008 and the constitution's single
  enforcement-point discipline.

## D9 — Dismissal suppression: append-only records + condition fingerprint

**Decision**: `escalation_dismissals` rows store
`(ticket_id, risk_reason, condition_fingerprint, dismissed_by, created_at)`.
`condition_fingerprint` is a short server-computed string identifying the
*occurrence*: for `unanswered_question` it is the unanswered question
comment's id; for `staleness` it is `entered_status_at` (ISO). Suppression
check at evaluation: a computed `(ticket, reason)` is hidden iff a dismissal
exists for `(ticket_id, reason, fingerprint)`.

This yields exactly the spec's lifecycle: same condition persists → same
fingerprint → stays hidden (FR-009, US3-1); condition resolves and a new
occurrence appears (new question asked, or ticket goes stale again after a
status/priority change) → new fingerprint → fresh flag (US3-2, FR-013);
different reason → different code → evaluated fresh.

**Rationale**: Without a fingerprint, one dismissal would suppress the reason
forever — violating "MUST re-evaluate fresh" once the situation changes again.
The fingerprint is one string column and is derived from data the evaluator
already computes; no timestamps-of-clearance tracking needed.

**Alternatives considered**:
- *Dismissal keyed by reason only, permanent* — rejected: fails US3-2's fresh
  re-evaluation.
- *Persisted flag rows with `superseded` state* — rejected: reintroduces the
  persisted-flag machinery D1 rejected.

## D10 — API surface: dedicated router, always-200 read, validated echo on write

**Decision**: New router `app/api/escalation.py`, prefix `/api/escalation-flags`,
registered alongside the others in `main.py` (own prefix ⇒ no interaction with
the parametrized `GET /api/tickets/{ticket_id}`; the triage-before-tickets
ordering constraint does not apply).

- `GET /api/escalation-flags` — `require_role(team_leader, super_admin)`.
  Always HTTP 200. Body: `{ flags: [...], summary: {active, applied, dismissed},
  evaluation: { layer: "ai" | "rule_based", reason?: Literal[misconfigured,
  unavailable, timeout, invalid_response] } }`. `response_model_exclude_none=True`
  (015 precedent).
- `POST /api/escalation-flags/{ticket_id}/escalate` — body echoes the
  recommendation from the GET (`risk_reason`, `suggested_priority`,
  `rationale`, `evaluation_layer`, `model`); server re-validates everything
  (scope, actionable status, strict ladder step) then applies via D8's
  governed path. Confirmation is the frontend modal; the server-side gate is
  the role/scope/validity validation — an invalid echo is a typed 409/422, and
  cancelling client-side sends nothing at all (FR-005: "closing the dialog
  changes nothing").
- `POST /api/escalation-flags/{ticket_id}/dismiss` — body `{risk_reason}`;
  fingerprint computed server-side from current data (client cannot forge a
  suppression). Idempotent-friendly: re-dismissing an already-suppressed
  condition is a typed 409, not a duplicate row.

**Rationale**: The echo-then-validate pattern is the 015 precedent
(`TriageSuggestionContext` echoed at ticket creation). Always-200 on the read
mirrors `triage-suggestion` (FR-011 forbids surfacing evaluation failures as
HTTP errors). Client-supplied `suggested_priority` cannot downgrade because
the server recomputes ladder legality against the locked ticket.

**Alternatives considered**:
- *Routes under `/api/tickets/…`* — rejected: forces registration-order
  coupling with the parametrized ticket routes for zero benefit.
- *Server-side re-detection at apply time instead of echo* — rejected: the
  flag is a view-time artifact; re-detection could legitimately differ seconds
  later and would silently substitute a different recommendation into the
  audit record. Validated echo records exactly what the human confirmed (015
  precedent, Principle VII traceability).

## D11 — Scoping and authorization: reuse `apply_scope` semantics + `require_role`

**Decision**:
- Flag list & summary: `stmt = await ticket_service.apply_scope(db, select(Ticket),
  viewer)` restricted to actionable statuses — identical scope to the team-leader
  dashboard section (Support Leaders + Super Admins see all; other leaders see
  their led teams' member tickets; members can't reach the endpoint at all).
- Escalate/dismiss authorization: `require_role(team_leader, super_admin)` on the
  route + a per-ticket scope check equivalent to `_can_see_ticket` for the acting
  leader; out-of-scope attempts get the same indistinguishable 404/403 treatment
  as existing forbidden actions (FR-008).

**Rationale**: FR-003 says flag visibility follows the existing role-scoped
visibility rules — `apply_scope` *is* those rules (used verbatim by the leader
dashboard and by `triage_service.get_insights`). `require_role` is the
constitutionally mandated single enforcement point for roles.

**Alternatives considered**: none — reuse is mandated by FR-003 and the
constitution (no inline role checks).

## D12 — AI adapter call: one batched enrichment per GET, capped

**Decision**: New `openai_client_adapter.escalation_enrich(candidates:
list[EscalationEnrichCandidate]) -> list[EscalationEnrichmentDraft]` — one
`chat.completions.parse` call (structured `response_format`, `temperature=0`,
`settings.openai_timeout_seconds`, identical `AiTimeout`/`AiUnavailable`/
`AiInvalidResponse` mapping) covering all candidates. Candidates are capped at
the 20 most severe per pass (module constant); the rest get template text.
Ticket content passed is exactly FR-014's allowed set (description, status,
priority, timestamps, question state) — no user-identifying data, category
names unnecessary here. The adapter remains the only `openai` import site.

**Rationale**: One call per dashboard load keeps latency and cost bounded
(SC-001); per-ticket calls would multiply latency by flag count. The 10 s
adapter timeout *is* the bounded wait; on expiry the deterministic output is
returned (D3). Zero new settings (spec assumption; 013/015 precedent).

**Alternatives considered**:
- *Per-flag calls* — rejected: latency/cost scaling.
- *Skip AI when candidate count is 0* — adopted implicitly (no call when
  nothing is flagged; `layer: "ai"`, no reason).

## D13 — Frontend placement: separate query on the dashboard, NeedsAttention integration

**Decision**: The flags section is a new `features/escalation/` component tree
rendered on the existing routed `/` dashboard for `super_admin`/`team_leader`
payload sections only, fed by its own TanStack query (`useEscalationFlags`)
so a slow AI enrichment cannot delay the dashboard payload (SC-001). While
loading/degraded, the section shows skeleton / calm note states; the summary
strip (US4) renders active/applied/dismissed counts from the same payload.
The Needs Attention queue gains one item ("At-risk tickets", count = active
flags) built client-side like the existing four items. Escalate/dismiss go
through the existing `Modal` primitive (Principle IX); TanStack cache
invalidation refetches flags after any mutation.

**Rationale**: The dashboard payload is one fetch (`useDashboard`); embedding
flags there would couple a 10 s-bounded AI call to every leader dashboard load
and contradict SC-001's "rather than delaying the dashboard". Team Members'
dashboards never mount the section nor call the endpoint (SC-005
byte-identical).

**Alternatives considered**:
- *Extend `Dashboard` schema with a flags section* — rejected: couples
  latencies and violates SC-001/SC-003 isolation.
- *Dedicated `/escalation-flags` route* — rejected for v1: the spec places the
  surface on the dashboard; no new primary view is needed (Principle VIII
  unaffected).
