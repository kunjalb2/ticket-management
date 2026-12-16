# Contract: `/api/escalation-flags` (feature 016)

The OpenAPI schema generated from the FastAPI routers below is the ONLY
frontend/backend contract (Constitution IV). This document describes it; the
Pydantic schemas in `backend/app/schemas/escalation.py` are normative. After
implementation: restart backend → `npm run generate-api` → frontend types come
from `src/api/schema.d.ts` only.

New router `app/api/escalation.py`, prefix `/api/escalation-flags`, tags
`["escalation"]`, registered alongside existing routers in `app/main.py`
(own prefix — no ordering dependency on the tickets router).

All three endpoints require a signed-in session; the role gate is
`require_role(UserRole.team_leader, UserRole.super_admin)` (Team Members get
403, indistinguishable from other forbidden actions — FR-008). Per-ticket scope
checks follow `ticket_service.apply_scope` / `_can_see_ticket` semantics
(FR-003; out-of-scope tickets are indistinguishable from nonexistent ones).

---

## `GET /api/escalation-flags`

Evaluate the caller's scope and return active flags + summary. **Always HTTP
200** when authorized (mirrors `POST /api/tickets/triage-suggestion`; FR-011:
evaluation failures are never HTTP errors). `response_model_exclude_none=True`.

### Response 200 — `EscalationFlagsOut`

```jsonc
{
  "flags": [
    {
      "ticket_id": 42,
      "status": "in_progress",
      "priority": "medium",
      "risk_reason": "staleness",            // "staleness" | "unanswered_question"
      "reason_text": "Open 6 days at medium priority with no recent activity",
      "entered_status_at": "2026-12-10T09:00:00Z",
      "last_activity_at": "2026-12-10T09:00:00Z",
      "awaiting_response": false,
      "suggested_priority": "high",          // null when priority == critical
      "rationale": "Stale beyond the medium-priority tolerance",  // null unless ai_enriched
      "evaluation_layer": "ai_enriched"      // "ai_enriched" | "rule_based"
    }
    // a ticket appears at most once (primary reason wins, D6)
  ],
  "summary": { "active": 3, "applied": 5, "dismissed": 2 },   // scoped to caller (US4)
  "evaluation": {
    "layer": "ai_enriched",                  // or "rule_based"
    "reason": null                           // "misconfigured" | "unavailable" | "timeout"
                                             // | "invalid_response" — machine-readable only,
                                             // never rendered as an error (FR-011)
  }
}
```

Degradation example (AI provider down — deterministic flags still returned, D3):

```jsonc
{
  "flags": [ { "…": "…", "reason_text": "template text", "rationale": null,
               "evaluation_layer": "rule_based" } ],
  "summary": { "active": 1, "applied": 5, "dismissed": 2 },
  "evaluation": { "layer": "rule_based", "reason": "unavailable" }
}
```

Errors: `401` (no session), `403` (non-leader role). No other error path.

---

## `POST /api/escalation-flags/{ticket_id}/escalate`

Apply a confirmed priority escalation through the governed path
(`ticket_service.change_priority`: lock → scope/role gate → actionable check →
strict ladder-step check → priority update → `priority_changed` history event →
`escalation_decision_records` audit row → single commit; D8).

### Request body — `EscalationApplyRequest` (validated echo of the flag, D10)

```jsonc
{
  "risk_reason": "staleness",
  "suggested_priority": "high",
  "rationale": "Stale beyond the medium-priority tolerance",   // optional
  "evaluation_layer": "ai_enriched",
  "model": "gpt-4.1-mini"                                      // optional, null when rule_based
}
```

The server re-validates everything against the locked ticket; the echo records
exactly what the human confirmed. A `suggested_priority` that is not strictly
one step above the ticket's current priority is rejected (no downgrades, no
skips). If the ticket is no longer actionable (e.g. `done`), reject.

### Responses

| Status | Body | When |
|--------|------|------|
| `200` | `EscalationApplyOut` `{ticket_id, previous_priority, new_priority}` | applied |
| `401` / `403` / `404` | standard | no session / non-leader / out-of-scope-or-missing ticket |
| `409` | typed conflict detail | lost race: another actor already brought the ticket to/above `suggested_priority`, or ticket no longer actionable (edge case: "one escalation applies, the other receives a normal conflict outcome") |
| `422` | validation detail | malformed body / illegal ladder step |

Side effects on 200 (single transaction): ticket priority updated; immutable
`TicketHistory(priority_changed)` row with the human actor and full
recommendation detail; immutable `escalation_decision_records` row
(recommendation + evaluation provenance + model snapshot + final value —
FR-007). Cancelled confirmation ⇒ no request ⇒ zero records (FR-005).

---

## `POST /api/escalation-flags/{ticket_id}/dismiss`

Record a dismissal against the flag's current occurrence.

### Request body — `EscalationDismissRequest`

```jsonc
{ "risk_reason": "unanswered_question" }
```

The condition fingerprint is computed **server-side** from current data
(unanswered question comment id / `entered_status_at`) — the client cannot
forge suppression of a future occurrence (D9/D10).

### Responses

| Status | Body | When |
|--------|------|------|
| `200` | `EscalationDismissOut` `{ticket_id, risk_reason}` | recorded; flag disappears while the same fingerprint holds |
| `401` / `403` / `404` | standard | as above |
| `409` | typed conflict detail | identical dismissal (same fingerprint) already recorded — idempotent guard, no duplicate row |

Side effects: one append-only `escalation_dismissals` row. The ticket itself is
never modified (FR-010). No history event (dismissal is advisory-surface state,
not ticket state).

---

## Non-goals locked by this contract

- No PATCH/PUT/DELETE on any escalation resource (records are append-only).
- No notification rows are written by this feature (nothing in the spec
  requires pinging anyone about an advisory flag).
- No changes to any existing endpoint's schema; the OpenAPI diff must contain
  only additions (new paths + new component schemas).
