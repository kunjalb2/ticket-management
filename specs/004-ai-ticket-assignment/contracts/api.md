# HTTP API Contract Deltas: AI-Based Ticket Assignment

**Feature**: `004-ai-ticket-assignment` | **Date**: 2026-10-31

**No new endpoints.** This feature extends the existing ticket contract
from `specs/003-ticket-lifecycle/contracts/api.md`. All 003 conventions
apply unchanged: base path `/api`, session-cookie auth, `{ "detail": string }`
errors, role names, and per-ticket visibility rules. The live OpenAPI
schema remains the authoritative contract (Constitution IV); frontend
types are regenerated with `npm run generate-api`.

## Changed type: `TicketHistoryEntry`

Two new `event_type` values and one new optional field:

```json
{
  "id": 7,
  "event_type": "ai_assigned",
  "actor": null,
  "from_status": null,
  "to_status": null,
  "previous_assignee": null,
  "new_assignee": { "id": 9, "full_name": "Sam Osei", "role": "team_member" },
  "reason": null,
  "detail": { ... } | null,
  "created_at": "2026-10-31T09:41:22"
}
```

| Field | Change | Notes |
|-------|--------|-------|
| `event_type` | + `"ai_assigned"`, `"ai_fallback"` | new enum values |
| `actor` | may now be `null` | AI events have no human actor |
| `detail` | **new, optional** | AI payloads below; **`null` unless the viewer is `super_admin` or the Support Team Leader** (FR-016/FR-017 — server-side filtering, never client-side hiding) |

All other entry types are unchanged; `detail` is always `null` for them.

## New payloads (`detail`)

### `ai_assigned` → `AiRecommendationDetail`

```json
{
  "model": "gpt-4.1-mini",
  "recommended_member_id": 9,
  "confidence": 0.87,
  "reasoning": "Sam's profile lists MySQL and performance troubleshooting, matching the ticket's slow-query complaint; the alternates lack database depth.",
  "ranked_alternatives": [
    { "member_id": 11, "confidence": 0.41, "reason": "General backend skills but no database specialization." }
  ],
  "inputs_summary": {
    "category_name": "Bug",
    "description_excerpt": "Login fails after password reset ...",
    "profiles_provided": 4
  }
}
```

### `ai_fallback` → `AiFallbackDetail`

```json
{ "reason": "timeout", "model": "gpt-4.1-mini" }
```

`reason` ∈ `disabled`, `unavailable`, `timeout`, `invalid_response`,
`no_active_members`, `candidate_not_eligible`, `rule_disqualified`
(FR-014). When no call was attempted (`disabled`, `no_active_members`),
`model` is `null`.

## Behavior contract (no endpoint changes, observable via existing ones)

- `POST /api/tickets` and `POST /api/tickets/{id}/approve` respond exactly
  as in 003 — response time and payload are unaffected by the AI flow
  (the call runs after the response, research D4). A subsequent
  `GET /api/tickets/{id}` may show `assigned_to` populated (AI assigned
  within the bounded time) or `null` with an `ai_fallback` history entry
  (FR-013).
- `GET /api/tickets/{id}/history` returns `ai_assigned` / `ai_fallback`
  entries to everyone who can see the ticket; only privileged viewers get
  non-null `detail`.
- `POST /api/tickets/{id}/assign` (003) is unchanged: super_admin /
  Support Team Leader only, active Support member target only. When the
  ticket has an `ai_assigned` entry, this call is the constitution's
  override: the existing `reassigned` entry is appended and the original
  `ai_assigned` entry remains immutable (FR-010/FR-011).

## Error contract

Unchanged from 003 — the AI flow produces **no new client-facing errors**:
any AI failure degrades to a fallback history entry, never a 4xx/5xx to
the ticket creator or assigner (FR-013/FR-015). `GET /history` itself
cannot fail because of the AI flow.

## Frontend contract

- Regenerate `src/api/schema.d.ts` (`npm run generate-api`); the generated
  `TicketHistoryEntry` type gains `detail` and the new event types — no
  hand-written duplicates (Constitution II).
- `TicketDetail` renders: `ai_assigned` entries as an "AI assignment"
  row; the recommendation panel (model, confidence, reasoning,
  alternatives) when `detail` is present (privileged viewers only — the
  payload is simply absent for others, so no client-side role check
  beyond existing nav conventions); `ai_fallback` entries as a
  "manual assignment available" notice with the reason.
- The existing assign/reassign control is the override UI; no new
  actions, no new pages (Constitution I).
