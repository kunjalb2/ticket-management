# API Contracts: AI Triage Suggestions (feature 015)

Pre-OpenAPI sketches of the HTTP contract changes. The generated `schema.d.ts` (via `npm run generate-api` after backend restart) remains the only frontend/backend contract — these sketches drive the Pydantic schemas in `backend/app/schemas/triage.py` and `ticket.py`.

All endpoints are cookie-session authenticated (`tm_session`); unauthenticated → 401 as everywhere else.

---

## 1. `POST /api/tickets/triage-suggestion` — request a triage suggestion

Explicit user action only (the "Suggest fields" button). Stateless; always responds `200` — AI-side failures are typed outcomes, never HTTP errors (FR-007).

**Request** (`TriageSuggestionRequest`):

```json
{ "description": "VPN drops every time I connect from home since this morning; I cannot reach any internal tools." }
```

- `description`: string, required, 1–2000 chars after trim (blank rejected with 422 by the schema validator — input-shape validation is not an AI failure).

**Response** (`TriageSuggestionResult`, always 200):

Success case (each part independently optional; `category` is resolved server-side against ACTIVE categories only):

```json
{
  "status": "suggestion",
  "category": { "id": 3, "name": "Network" },
  "priority": "high",
  "summary": "Intermittent VPN disconnects blocking internal tool access from home network",
  "rationale": "Work is fully blocked and the issue started today, so high rather than critical."
}
```

No-suggestion case (machine-readable reason, US2):

```json
{ "status": "no_suggestion", "reason": "misconfigured" }
```

`reason` ∈ `misconfigured | unavailable | timeout | invalid_response | no_matching_category | insufficient_input`.

**Error paths** (the only HTTP errors): `401` unauthenticated; `422` malformed body. AI unconfigured/unavailable/timeout/malformed/unmatched/insufficient-input are **not** errors — they are `no_suggestion` outcomes.

---

## 2. `POST /api/tickets` — additive optional field (existing endpoint, backwards compatible)

`TicketCreate` gains one optional field. Behavior without it is byte-identical to today (US1-5).

**Request addition** (`TriageSuggestionContext | null`, default null — present only when a suggestion strip was displayed for this form session):

```json
{
  "category_id": 3,
  "description": "VPN drops every time I connect from home since this morning; I cannot reach any internal tools.",
  "priority": "high",
  "triage_suggestion": {
    "applied": true,
    "category_id": 3,
    "category_name": "Network",
    "priority": "high",
    "summary": "Intermittent VPN disconnects blocking internal tool access from home network",
    "rationale": "Work is fully blocked and the issue started today, so high rather than critical."
  }
}
```

- Omitted / `null` (dismissed strip or never requested) → no outcome row (US3-3, FR-006).
- `applied: false` → outcome row classified "unused".
- Outcome recording is best-effort in a separate post-commit transaction: recording failures never affect the 201 response (FR-011).

**Response**: unchanged `TicketOut` (201). No suggestion data in the response — the audit trail is read via endpoint 3.

---

## 3. `GET /api/tickets/triage-insights` — leader-scoped suggestion accuracy

Role-gated: Team Leader or Super Admin only (`require_role`); Team Members get `403` (FR-010, US4-3). Scope follows `ticket_service.apply_scope`: Support Team Leaders and Super Admins see all outcomes; other Team Leaders see outcomes for tickets created by/assigned to their led teams' members.

**Response** (`TriageInsights`, 200):

```json
{
  "total": 42,
  "applied": 25,
  "overridden": 9,
  "unused": 8,
  "category_overrides": [
    { "from_category_id": 7, "from_category_name": "Hardware", "to_category_id": 3, "to_category_name": "Network", "count": 4 },
    { "from_category_id": 2, "from_category_name": "Software", "to_category_id": 5, "to_category_name": "Access", "count": 2 }
  ]
}
```

- Classification per the data model: applied / overridden / unused derived from `applied` + final-vs-suggested category comparison.
- `category_overrides` lists only override pairs (`applied && ticket.category_id != suggested_category_id`), sorted by `count` descending — the taxonomy-gap signal (SC-005).
- Snapshot `from/to_category_name` values come from the outcome rows / live categories respectively (`to_category_id` always resolves — it is the ticket's real category).

**Error paths**: `401` unauthenticated; `403` non-leader role (indistinguishable body from other 403s).

---

## Frontend consumption contract

- Types come exclusively from regenerated `src/api/schema.d.ts` via `src/api/client.ts` (Constitution II/IV) — no hand-written duplicates.
- New TanStack mutation hook `useTriageSuggestion` calls endpoint 1; latest-response-wins sequencing lives client-side (FR-013); no new server state.
- Apply mutates only `NewTicketPage` local form state; Dismiss clears it; the create mutation (existing `useCreateTicket`) attaches `triage_suggestion` only when the strip was visible at submit.
