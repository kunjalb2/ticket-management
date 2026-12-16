# Phase 1 Data Model: Escalation Risk Flags

Feature: 016-escalation-risk-flags · Date: 2026-12-16

Design principle: **flags are derived, records are appended.** Only two new
persisted entities exist (dismissals, decision records) — both append-only,
neither ever modifies a ticket by itself. Everything else (the flag list,
summary counts) is computed at view time per research D1/D2.

---

## New persisted entities (migration `0010_escalation_risk_records.py`)

### `escalation_dismissals` — Dismissal Record (US3, FR-009/FR-010)

Append-only; immutable once written; never touches the ticket.

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | BigInteger PK | autoincrement | |
| `ticket_id` | BigInteger | FK → `tickets.id`, NOT NULL | target ticket |
| `risk_reason` | ENUM(`staleness`, `unanswered_question`) | NOT NULL | reason dismissed against |
| `condition_fingerprint` | String(64) | NOT NULL | server-derived occurrence id (D9): question comment id, or `entered_status_at` ISO |
| `dismissed_by` | BigInteger | FK → `users.id`, NOT NULL | acting leader (US3-3: who) |
| `created_at` | DateTime | server_default now | when (US3-3) |

Indexes: `(ticket_id, risk_reason, condition_fingerprint)` composite — the
suppression lookup; `ticket_id` alone for scope-count aggregation.

No `updated_at`: append-only by design (audit integrity, same posture as
`triage_suggestion_outcomes`). No update/delete path exists.

### `escalation_decision_records` — Escalation Decision Record (US2, FR-007)

The immutable audit row for an applied escalation. Written in the same locked
transaction as the priority change; links to exactly one ticket. One row per
applied escalation.

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | BigInteger PK | autoincrement | |
| `ticket_id` | BigInteger | FK → `tickets.id`, NOT NULL | |
| `risk_reason` | ENUM(`staleness`, `unanswered_question`) | NOT NULL | original recommendation: reason |
| `suggested_priority` | `ticket_priority_enum` | NOT NULL | original recommendation: suggested value |
| `rationale` | String(500) | NULL | AI/human-facing rationale text accompanying the recommendation |
| `evaluation_layer` | ENUM(`ai_enriched`, `rule_based`) | NOT NULL | which evaluation produced it (provenance, FR-007) |
| `model` | String(100) | NULL | provider model snapshot when `ai_enriched`, else NULL (mirrors `triage_suggestion_outcomes.model`) |
| `final_priority` | `ticket_priority_enum` | NOT NULL | final applied value (read from the ticket inside the transaction) |
| `acted_by` | BigInteger | FK → `users.id`, NOT NULL | the human decision-maker |
| `created_at` | DateTime | server_default now | decision time |

Indexes: `ticket_id` (per-ticket audit + scope counts); `acted_by` (SC-004
per-leader action ratio).

"Human decision" is recorded as: the record exists at all = decision was
"apply" (a cancel writes nothing, FR-005); `acted_by` + `created_at` + the
paired `priority_changed` history event carry the decision's traceable trail.

## Extended entity

### `TicketHistory` (`app/models/ticket_history.py`)

- `HistoryEventType` gains `priority_changed` (native MySQL ENUM widen in
  migration `0010`, precedent `0007`). Value fits the existing 20-char width.
- Row written by `ticket_service.change_priority`: `actor_id` = acting leader
  (NOT NULL — human actor per FR-006), `detail` JSON =
  `{previous_priority, new_priority, recommendation: {risk_reason,
  suggested_priority, evaluation_layer, model|null, rationale|null}}`,
  `from_status`/`to_status` = unchanged ticket status (pattern used by
  `assigned`/`reassigned` events, which also don't change status).

## Existing entities consumed (no changes)

| Entity | Use |
|--------|-----|
| `Ticket` (`status`, `priority`, `created_at`, `updated_at`) | actionable-status filter; detection inputs |
| `TicketHistory` (`status_changed` + all event timestamps) | `entered_status_at`, `last_activity_at` (D4) |
| `TicketComment` via `comment_service.awaiting_response_map` | unanswered-question signal (D5) |
| `User` / `TeamLeader` / `Team` | leader scope via `ticket_service.apply_scope` / `_can_see_ticket` (D11) |

## Derived (never persisted) types — Pydantic schemas in `app/schemas/escalation.py`

```text
RiskReason            = Literal["staleness", "unanswered_question"]
EvaluationLayer       = Literal["ai_enriched", "rule_based"]
DegradationReason     = Literal["misconfigured", "unavailable", "timeout", "invalid_response"]

EscalationFlagOut:
    ticket_id: int
    status: TicketStatus            # actionable status at evaluation time
    priority: TicketPriority        # current priority
    risk_reason: RiskReason         # primary reason (D6)
    reason_text: str                # plain-language reason (AI-enriched or template)
    entered_status_at: datetime     # detection evidence (D4)
    last_activity_at: datetime
    awaiting_response: bool         # True when primary reason is unanswered_question
    suggested_priority: TicketPriority | None   # one ladder step up; None at critical (D7)
    rationale: str | None           # AI escalation rationale when enriched
    evaluation_layer: EvaluationLayer

EvaluationStatus:
    layer: EvaluationLayer
    reason: DegradationReason | None      # present iff layer == "rule_based" due to degradation
                                          # (absent when rule_based because zero candidates / key empty
                                          #  is reported as layer "rule_based" with reason "misconfigured")

EscalationSummaryOut:                 # US4, FR-015 — scoped counts (D11 scope)
    active: int                      # len(flags)
    applied: int                     # decision records joined to scoped tickets
    dismissed: int                   # dismissal records joined to scoped tickets

EscalationFlagsOut:                   # GET response — always HTTP 200
    flags: list[EscalationFlagOut]
    summary: EscalationSummaryOut
    evaluation: EvaluationStatus

EscalationApplyRequest:               # validated echo (D10)
    risk_reason: RiskReason
    suggested_priority: TicketPriority
    rationale: str | None
    evaluation_layer: EvaluationLayer
    model: str | None

EscalationApplyOut:
    ticket_id: int
    previous_priority: TicketPriority
    new_priority: TicketPriority

EscalationDismissRequest:
    risk_reason: RiskReason           # fingerprint computed server-side (D9/D10)

EscalationDismissOut:
    ticket_id: int
    risk_reason: RiskReason
```

## State transitions

**Flag (derived lifecycle)** — no stored state machine; transitions are
implications of the derivation rules:

```text
(condition true) AND (no dismissal for fingerprint)
    → ACTIVE (shown)
condition false
    → not computed at all (auto-clears, FR-013 — no dismissal needed)
condition true AND dismissal exists for (ticket, reason, fingerprint)
    → SUPPRESSED (hidden)
condition re-occurs with NEW fingerprint (new question / reset clock)
    → ACTIVE again (fresh, US3-2)
ticket leaves actionable set (terminal or pending_approval)
    → never computed (edge case: stops being flagged immediately)
```

**Applied escalation (transactional, D8)**:

```text
POST escalate (leader, in scope, actionable, suggested > current, lock acquired)
    → ticket.priority = suggested_priority
    → TicketHistory(priority_changed, actor=leader, detail=recommendation)
    → EscalationDecisionRecord(recommendation + decision + final value)
    → COMMIT (all-or-nothing)
POST escalate on ticket already at/above suggested (lost race)
    → 409 conflict outcome; ticket and records untouched
cancel / dialog close
    → no request sent; zero records (FR-005)
```

## Detection algorithm (single pass, `escalation_service.list_flags`)

1. Scope: `apply_scope(select(Ticket))` ∩ status ∈ {open, in_progress, on_hold}.
2. Batch-load per-ticket history (one `IN` query, grouped in Python — the
   `awaiting_response_map` precedent) → `entered_status_at`, `last_activity_at`.
3. `awaiting_response_map` for the batch (one more `IN` query).
4. Per ticket: pick primary reason (D6); compute staleness per thresholds (D4);
   suggestion per ladder (D7); fingerprint (D9).
5. One suppression query: `escalation_dismissals WHERE ticket_id IN (batch)`
   → hide matching fingerprints.
6. Order candidates by severity (unanswered first, then shortest remaining
   tolerance margin), cap 20 for the AI enrichment call (D12); merge enriched
   text or template text per candidate.
7. Summary counts: `active = len(flags)`; `applied` / `dismissed` via two
   counted joins of the record tables against the scoped ticket set (batched,
   never N+1).

Any `AiError` subclass is caught between steps 6's call and the merge and
becomes `evaluation.reason` with template text — it can never fail the request
(FR-011/FR-012, SC-003).
