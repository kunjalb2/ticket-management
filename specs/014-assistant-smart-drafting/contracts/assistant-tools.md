# Contract: Assistant Tool Surface (model ↔ server)

Feature: 014-assistant-smart-drafting | Date: 2026-12-10

## HTTP API contract

**Unchanged.** `GET/POST/DELETE /api/assistant/messages` keep identical
request/response schemas (`AssistantThreadResponse`, `AssistantTurnResponse`,
pending-action discriminated union). The OpenAPI schema does not change; no
`npm run generate-api` is required. This document specifies the *internal*
tool-surface contract between the model and `assistant_tools.py` — the only
interface this feature modifies.

## Read tools (grounding)

### `get_ticket` — unchanged
### `search_tickets` — unchanged
### `get_my_notifications` — unchanged

### `list_categories` — NEW

Returns the active ticket categories so the model can ground category
matching (spec FR-003) instead of asking the user.

```jsonc
// parameters: none (no args object required by the model)
// result:
{
  "categories": [
    { "id": 1, "name": "IT Support" },
    { "name": "..." }
  ]
}
```

- Sources `category_service.list_categories(db)` with the default
  `include_inactive=False` — active categories only.
- Read-only; exposes no user-specific or sensitive data (categories are global).

## Draft tools (propose only — never write)

### `propose_ticket` — behavior contract rewritten (schema unchanged)

Parameters (unchanged): `description` (required), `category_id` (required),
`priority` (required, enum low|medium|high|critical).

**New tool description**: derive all three fields yourself — match the
request to the closest active category (call `list_categories` first if
category context is needed), choose priority from the urgency in the request
(work-blocking/locked-out ⇒ critical), compose a clear description opening
with a concise problem statement plus the user's own words — then call this
tool with the complete draft in the same turn. Do NOT ask the user for
category or priority. Ask a question only when no plausible category exists
among the active categories. Drafting creates nothing; the user must
explicitly confirm.

Result marker (unchanged shape): `{"draft_created": true, "kind":
"create_ticket", "draft": {...}, "instruction": "..."}`.

### `propose_comment` — behavior contract rewritten (schema unchanged)

Parameters (unchanged): `ticket_id` (required), `body` (required),
`is_question` (optional).

**New tool description**: resolve the target ticket from the request or the
conversation context before calling; if the reference matches exactly one
visible ticket, proceed with it; if genuinely ambiguous among several, ask
the user ONE disambiguating question listing the candidates. Infer
`is_question` from whether the user is asking the respondent a question.

Result marker: unchanged, including the draft-time visibility check
(`ticket_not_found` / `ticket_not_visible`).

## Deterministic reply handling (`assistant_service.send_message`)

| Immediate next user reply (normalized) | Behavior |
|---|---|
| In `AFFIRMATIVE_REPLIES` (existing set, incl. "confirm") | Execute the exact pending draft via the UI-identical service path; report result honestly; pending voided regardless of outcome |
| In `CANCELLATION_REPLIES` (new: "cancel", "no", "don't", "discard", "never mind", "forget it") | Void the pending action; store honest "draft dropped" reply; **model not invoked** |
| Any other reply | Void the pending action (existing rule); run a normal model turn |

Fail-safe rule: sets are small and exact; anything ambiguous is NOT a
confirmation and NOT a cancellation.

## UI behavioral contract (frontend)

- `PendingActionCard` renders every draft field (tickets: description,
  category name + priority badge; comments: ticket number, body, question
  flag) with Confirm/Cancel buttons that send `"confirm"` / `"cancel"`
  through the existing send mutation — identical server effect to typing
  those words.
- Category *name* on the card is display-only, resolved from the existing
  categories query; falls back to `Category #<id>` if the name is
  unavailable. The confirmation still shows the same `payload` the API holds.
