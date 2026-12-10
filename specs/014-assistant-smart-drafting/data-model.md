# Data Model: Assistant Smart Drafting & UI Polish

Feature: 014-assistant-smart-drafting | Date: 2026-12-10

## Schema changes

**None.** This feature introduces no new tables, columns, enums, or migrations.
It changes model-facing instructions (system prompt, tool descriptions), adds
one read-only tool, adds one in-code constant set, and changes frontend
presentation. All persistence remains in the feature-013 schema
(migration `0008_assistant_conversation.py`).

## Entities (existing, reused unchanged)

### AssistantMessage
Unchanged. Role (`user` | `assistant`), content, timestamp. The bounded
40-message reasoning window doubles as the **Conversation Context** the spec
describes: vague references ("that ticket", "the other one") are resolved by
the model reasoning over this window — no new stored field is needed.

### AssistantPendingAction
Unchanged: `user_id`, `kind` (`create_ticket` | `add_comment`), `payload`
(JSON), `status` (`pending`), timestamps. At most one pending action per user;
`propose_*` supersedes any live draft; execution or cancellation voids it.

**Payload semantics (enriched by instruction, not by schema)**:

- `create_ticket` → `TicketDraftPayload` (`description`, `category_id`,
  `priority`) — unchanged fields. What changes is *how complete the payload
  is on first proposal*: the model now fills all three fields by inference
  (category grounded via the new `list_categories` tool; priority via the
  prompt rules) instead of asking the user.
- `add_comment` → `CommentDraftPayload` (`ticket_id`, `body`, `is_question`)
  — unchanged; the model now infers `ticket_id` from conversation context
  before proposing instead of asking.

### Category (existing, read by the new tool)
`list_categories` exposes only `id` and `name` of **active** categories —
the same scoping `category_service.list_categories(db)` already applies
(`include_inactive=False` default). The assistant never sees or proposes an
inactive or nonexistent category (spec FR-003, SC-003).

## Derived / behavioral state (not persisted)

### Deterministic reply sets (in-code constants, `assistant_service.py`)

- `AFFIRMATIVE_REPLIES` (existing): exact-match confirmation of the pending
  content → executes the draft through the UI-identical service path.
- `CANCELLATION_REPLIES` (new): exact-match cancellation → voids the pending
  action, stores an honest "draft dropped" reply, model not invoked.
- Any other reply: voids the pending action (existing behavior) and runs a
  normal model turn.

### Priority inference mapping (prompt rules, not data)

| User's message signals | Inferred priority |
|---|---|
| Explicit priority stated | Used verbatim |
| Blocked from working / locked out of production or client system | critical |
| Degraded-but-working, deadline pressure, elevated impact | high |
| Routine request, no urgency signals | low / medium |

## State transitions

Unchanged from feature 013 — the draft lifecycle remains:
`propose (pending) → confirm (executed via UI-identical service) | cancel /
unrelated message / modification (voided, re-draft requires a fresh proposal)`.
Feature 014 adds no transitions; it makes the *entry* into `pending`
one-turn-complete.
