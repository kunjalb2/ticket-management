# Data Model: AI Triage Suggestions (feature 015)

One new table, one new enum, plus an additive optional field on the existing `TicketCreate` schema. No changes to existing tables.

## Entity: TriageSuggestionOutcome

Immutable audit record tying one displayed AI triage recommendation to one created ticket (FR-009, Principle VII). Model: `backend/app/models/triage_suggestion_outcome.py`, table `triage_suggestion_outcomes`, migration `0009_triage_suggestion_outcomes.py` (`revision="0009"`, `down_revision="0008"`).

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | `BigInteger` | PK, autoincrement | |
| `ticket_id` | `BigInteger` | FK → `tickets.id`, **unique**, not null, `ON DELETE CASCADE` | Exactly one outcome per ticket |
| `applied` | `Boolean` | not null | Human decision: did the user click Apply |
| `suggested_category_id` | `BigInteger` | FK → `categories.id`, **nullable** | Set only when the proposed category matched an active category. Plain FK is safe: categories are soft-deleted (`is_active`), never row-deleted. Nullable because the category part may be absent/dropped |
| `suggested_category_name` | `String(80)` | nullable | **Snapshot** of the matched name at suggestion time — the breakdown survives renames |
| `suggested_priority` | `ticket_priority_enum` | nullable | Reuses the existing native enum; null when absent/dropped |
| `suggested_summary` | `String(300)` | nullable | One-line tightened summary (display/audit only — never stored on the ticket) |
| `suggested_rationale` | `String(500)` | nullable | Brief reasoning shown in the strip |
| `model` | `String(100)` | nullable | Snapshot of `settings.openai_model` (Principle VII: recommendation version) |
| `created_at` | `DateTime` | not null, server default now | From `TimestampMixin` convention |

**Relationships**: `ticket` (one-to-one back-populate), `suggested_category` (optional, `lazy="selectin"` matching ticket model conventions).

**Immutability rules** (FR-009 / D10): insert-only — no update/delete endpoints or service functions; a row is written once, in its own transaction, immediately after ticket creation commits. Failed writes degrade to an unrecorded suggestion with a server-side log (FR-011).

**Derived classification** (not stored — computed by `triage_service` for insights):
- `applied` = true, `ticket.category_id == suggested_category_id` → **applied**
- `applied` = true, `ticket.category_id != suggested_category_id` (incl. suggested_category null) → **overridden**
- `applied` = false → **unused**
- No row (dismissed / never requested) → no classification, no trace (US3-3)

## Enum: TriageNoSuggestionReason

Machine-readable reason on the typed no-suggestion outcome (FR-007). Values: `misconfigured`, `unavailable`, `timeout`, `invalid_response`, `no_matching_category`, `insufficient_input`. Not persisted — exists only in the API schema (`schemas/triage.py`).

## Value object: Suggestion Request Result (not persisted)

The typed result of one `POST /api/tickets/triage-suggestion` call:

```text
TriageSuggestionResult:
  status: "suggestion" | "no_suggestion"
  # when status == "suggestion" (each part independently optional, FR-002):
  category: { id: int, name: string } | null   # resolved server-side against ACTIVE categories
  priority: "low" | "medium" | "high" | "critical" | null
  summary: string | null
  rationale: string | null
  # when status == "no_suggestion":
  reason: TriageNoSuggestionReason
```

Persisted **only** in derived form: if the strip leads to a created ticket, the frontend echoes the shown parts back as `TriageSuggestionContext` on the create payload → row above.

## Additive schema: TicketCreate.triage_suggestion

```text
TriageSuggestionContext (optional on POST /api/tickets):
  applied: boolean
  category_id: int | null        # suggested category (the ticket's real category_id is the final value)
  category_name: string | null   # snapshot as shown
  priority: enum | null
  summary: string | null
  rationale: string | null
```

Server treats this as client-attested audit context (same trust model as feature-009's `source: "board"`); the **final** submitted values are read from the created ticket, never from this context. Absent/null → no outcome row.

## State transitions

No entity state machine. Client-side strip lifecycle (presentational only): `hidden → loading → shown → (applied | dismissed)`; any in-flight response is discarded on submit (FR-013). Server-side suggestion requests are stateless.

## Validation rules summary

- Suggest request: `description` required, 1–2000 chars after trim (same validator discipline as `TicketCreate.description`); trimmed length < 20 → `no_suggestion`/`insufficient_input` without an AI call.
- Outcome context: `applied` required; all suggested parts optional; `summary` ≤ 300, `rationale` ≤ 500.
- Insights: no path params; role-gated + scope-filtered.
