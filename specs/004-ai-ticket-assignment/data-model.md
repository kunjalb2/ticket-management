# Data Model: AI-Based Ticket Assignment

**Feature**: `004-ai-ticket-assignment` | **Date**: 2026-10-31

No new tables. This feature alters `ticket_history` (migration `0004`) and
adds two Pydantic v2 schemas that define the AI contract and the persisted
`detail` payloads. Everything else — `tickets`, `users`, `skill_profiles`,
`categories` — is read-only for this feature, exactly as defined in 001–003.

## Entity Relationship Overview

```text
Ticket ── ticket_id ▶ TicketHistory  (altered: actor_id nullable,
           (existing)                 + ai_assigned / ai_fallback events,
                                      + detail JSON)

Users (active Support members) ── read as candidate profiles (FR-001)
SkillProfile (skills, bio, years) ── read as candidate profiles (FR-001)
OpenAI API ◀── one bounded call per ticket at the assignment stage
               (D1/D4); response validated into RecommendationResponse
```

## Migration 0004 — `0004_ai_assignment_history.py`

Single reversible migration on `ticket_history`:

| Change | From (003) | To (004) |
|--------|-----------|----------|
| `event_type` | ENUM: `created, approved, rejected, assigned, reassigned, status_changed` | + `ai_assigned`, `ai_fallback` (native MySQL ENUM(20) alteration, additive) |
| `actor_id` | `NOT NULL` FK → users | **nullable** FK → users (AI events have no human actor; all 003-written rows keep their actors) |
| `detail` | — | new nullable `JSON` column (typed payloads below) |

Downgrade restores the 003 column shape; it fails only if `ai_assigned` /
`ai_fallback` rows exist (documented in the migration: delete this
feature's history rows first, or keep them — see tasks for the exact
downgrade policy: rows with NULL actor are removed, restoring NOT NULL).

## Enums

`HistoryEventType` gains two values (defined in
`backend/app/models/ticket_history.py`, mirroring 003's single-source-of-
truth pattern):

| Event | Actor | Meaning |
|-------|-------|---------|
| `ai_assigned` | `NULL` (system/AI) | Ticket auto-assigned from an AI recommendation; `new_assignee_id` = recommended member; `detail` = `AiRecommendationDetail` |
| `ai_fallback` | `NULL` (system/AI) | AI attempt failed or was skipped; `detail` = `AiFallbackDetail`; ticket stays OPEN/unassigned |

`assigned` / `reassigned` (human actor) are unchanged — a `reassigned`
following an `ai_assigned` **is** the constitution-mandated override record
(FR-010; research D5).

## Pydantic Schemas (`backend/app/schemas/ai_recommendation.py`)

### `RecommendationResponse` — the AI's structured output (research D3)

Sent to the model as a strict JSON schema via
`chat.completions.parse(response_format=RecommendationResponse)`; parsed
back into a validated instance or the call is a failure (FR-004).

| Field | Type | Constraints |
|-------|------|-------------|
| `recommended_member_id` | `int` | must map to an active Support member at assignment time (FR-004/FR-018, research D7) |
| `confidence` | `float` | `ge=0, le=1` |
| `reasoning` | `str` | 1–1500 chars, plain language (SC-002) |
| `ranked_alternatives` | `list[RankedMember]` | 0–10 entries, never auto-assigned (spec edge case) |

`RankedMember`: `member_id: int`, `confidence: float (ge=0 le=1)`,
`reason: str (1..500)`.

### `AiRecommendationDetail` — persisted in `ticket_history.detail` for `ai_assigned`

| Field | Type | Notes |
|-------|------|-------|
| `model` | `str` | e.g. `"gpt-4.1-mini"` — traceability of *which* model decided (Principle VII) |
| `recommended_member_id` | `int` | the member actually assigned |
| `confidence` | `float` | 0–1 |
| `reasoning` | `str` | verbatim from the AI |
| `ranked_alternatives` | `list[RankedMember]` | for future rule use (spec edge case) |
| `inputs_summary` | `AiInputsSummary` | category name, first 200 chars of description, count of profiles provided (FR-007 "inputs the recommendation was based on") |

### `AiFallbackDetail` — persisted for `ai_fallback`

| Field | Type | Notes |
|-------|------|-------|
| `reason` | `AiFallbackReason` enum | see below |
| `model` | `str \| None` | set when the failure occurred after a call was attempted |

`AiFallbackReason` values (FR-014's reason list):
`disabled`, `unavailable`, `timeout`, `invalid_response`,
`no_active_members`, `candidate_not_eligible`, `rule_disqualified`.

### API exposure — `TicketHistoryOut` extension (`app/schemas/ticket.py`)

`detail: AiRecommendationDetail | AiFallbackDetail | None`. Serialized as
the typed payload **only** for super_admin and the Support Team Leader
(FR-016/FR-017, research D6); `None` for all other viewers. OpenAPI
documents it as optional — hidden fields never cross the contract for
unprivileged roles (Constitution IV).

## Validation Rules (service-enforced, `ai_assignment_service`)

1. Request is built only when ≥1 active Support member exists
   (else `ai_fallback(no_active_members)`).
2. `RecommendationResponse` parse failure ⇒ `invalid_response`.
3. Candidate re-check inside the assignment row lock: active + Support
   team ⇒ else `candidate_not_eligible` (research D7).
4. Ticket still `status=open` and `assigned_to=None` inside the lock ⇒
   else discard silently (no history entry; a human or a previous task
   already resolved the ticket — spec edge case).
5. Success writes `ai_assigned` with `detail` in the same transaction as
   the assignee update (003 append-only discipline).

## State / Flow Impact

No change to `ticket_state_machine` or any 003 transition. The feature
occupies exactly one seam: after a commit that leaves a ticket OPEN and
unassigned (create in a no-approval category; approve), the background
task may transition *nothing but* `assigned_to` via the 003 assignment
rules (research D4).

## Assignment Rules Hook (out of scope, reserved)

The spec's configurable rules (FR-006) have no defined rule set in this
version. The service isolates a single predicate site
(`_rule_disqualifies(candidate) -> bool`, constant `False` today) so a
future workload-cap feature implements its check there and returns
`rule_disqualified` without touching the flow. No settings surface, no
table — added when a real rule exists (Principle I / YAGNI).
