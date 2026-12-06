# Research: AI-Based Ticket Assignment

**Feature**: `004-ai-ticket-assignment` | **Date**: 2026-10-31

Resolves every design unknown for the spec. Follows the decision format of
`003-ticket-lifecycle/research.md` (Decision / Rationale / Alternatives).

---

## D1 — How is the OpenAI API called? (SDK vs raw HTTP)

**Decision**: Official `openai` Python SDK (>=1.40), `AsyncOpenAI` client,
`chat.completions.parse(...)` — the structured-outputs helper that takes a
Pydantic model, sends its JSON Schema as a strict `response_format`, and
returns a validated Pydantic instance.

**Rationale**: The SDK gives us, for one dependency: typed request/response,
native Pydantic structured outputs (matches the spec assumption and
Constitution II), automatic retry with backoff on transient errors
(counts toward FR-013 resilience without our code), and configurable
timeout (FR-003). Hand-rolling this over `httpx` would duplicate
retry/timeout/schema plumbing for zero added capability. `httpx` is already
in the project but only as a dev/test dependency — using it as the runtime
HTTP client for a vendor API would be exactly the kind of hand-rolled
plumbing Principle I rejects when a maintained library exists.

**Alternatives considered**:
- *Raw `httpx` POST to `/v1/chat/completions` with `response_format: json_schema`* — no new dependency, but we hand-maintain retries, timeout, error taxonomy, and JSON-schema encoding; rejected (I).
- *Responses API (`responses.parse`)* — equivalent capability; `chat.completions.parse` is the more widely documented path for simple single-turn requests; the adapter module isolates this choice so switching is one file (D3).
- *LangChain/agent frameworks* — massive over-abstraction for one request; rejected outright (I).

**Note**: the adapter (`openai_client_adapter.py`) is the only module that
imports `openai`; tests stub it, so no live API call ever happens in CI.

---

## D2 — Which model? (user constraint: cheap yet effective)

**Decision**: `gpt-4.1-mini` as the default, exposed as a setting
(`openai_model`) so it can be changed per environment without code changes.

**Rationale**: `gpt-4.1-mini` is in OpenAI's cheap tier (~$0.40/$1.60 per
1M input/output tokens at the time of writing), supports structured
outputs, and comfortably handles this task shape: a single-turn ranking of
a handful of candidate profiles against one ticket description — a
classification-grade task, not a reasoning-heavy one. At the scale in scope
(hundreds–low thousands of tickets), the whole feature costs cents per
month. The setting makes "cheap yet effective" a deploy-time choice.

**Alternatives considered**:
- *`gpt-4o-mini`* — similar cost/capability, older generation; fine fallback, kept as a one-env-var switch.
- *`gpt-5-mini` / `gpt-5-nano` with `reasoning_effort: "low"`* — newer and capable, but adds reasoning-latency variance to a 10s-bounded call for no accuracy gain on this task; noted as an alternative the setting enables.
- *Embeddings + cosine similarity instead of a chat model* — cheaper still, but cannot produce the plain-language reasoning the spec requires (FR-002/FR-007, SC-002); rejected.

---

## D3 — What is the structured output contract?

**Decision**: `RecommendationResponse` (Pydantic v2, `app/schemas/ai_recommendation.py`):

```text
recommended_member_id: int          # must be a users.id of an active Support member
confidence: float                   # 0.0–1.0, ge=0 le=1
reasoning: str                      # plain language, 1..1500 chars (SC-002)
ranked_alternatives: list[RankedMember]   # 0..10 entries
  RankedMember: { member_id: int, confidence: float, reason: str }
```

Sent via `chat.completions.parse(response_format=RecommendationResponse)` —
strict mode (no additional properties), so the model's answer either parses
into this shape or the call is treated as failed (FR-004).

**Rationale**: Exactly the fields the spec requires (FR-002): identifiable
top candidate, confidence, reasoning, ranked remaining candidates (spec
edge case stores them for future rules). Pydantic constraints (`ge/le`,
lengths) make "unusable response" mechanically detectable instead of
judgment-call. `temperature=0` for reproducibility.

**Alternatives considered**:
- *Freeform text parsed later* — violates the spec assumption; rejected.
- *`member_id` as email/username instead of `users.id`* — id is unambiguous and already known to the model only via what we send; we include `id` explicitly in the candidate list we provide. Rejected email form (PII in prompts for no benefit).

---

## D4 — When and where does the AI call run? (sync vs background)

**Decision**: After `create_ticket` (no-approval category) and
`approve_ticket` commit, the router enqueues a FastAPI `BackgroundTask`
that runs `ai_assignment_service.run_for_ticket(ticket_id)` with its **own**
DB session. The AI call is bounded by `openai_timeout_seconds` (default
10s). The background task re-locks the ticket row and re-validates
status=open, assigned_to=None before assigning (FR-008).

**Rationale**: Spec SC-005 allows up to 10s for assignment — running the
call inside the create/approve request would stall the creator's HTTP
response for seconds on every ticket, which contradicts the 003
performance goal (<1s perceived) for zero spec benefit. A background task
keeps creation instant and satisfies "creation MUST NOT block on AI
failure" (FR-013/FR-015) trivially: the response is already sent. The
in-lock re-validation preserves 003's concurrency rule — a manual
assignment racing the AI simply wins, and the AI task then discards its
result (spec edge case). No in-process state survives the request: if a
worker dies mid-task the ticket is left OPEN/unassigned — behaviorally
identical to an AI outage, which the manual flow (FR-013) already covers.
At the scale in scope, a task queue (Celery/ARQ) would be speculative
infrastructure (Principle I).

**Alternatives considered**:
- *Inline await in the endpoint* — simplest code, but blocks the creator up to 10s on every ticket; rejected.
- *Celery/ARQ + broker* — durable retries, new infra, new failure modes; unjustified at this scale; rejected (I, V).
- *`asyncio.create_task` fire-and-forget* — equivalent lifecycle risk to BackgroundTask but unmanaged/untested; FastAPI BackgroundTasks are the framework-native form; rejected.

---

## D5 — How are the AI recommendation, fallback, and override stored?

**Decision**: No new table. Extend `ticket_history` (migration `0004`):
1. `actor_id` becomes **nullable** — AI events have no human actor.
2. `HistoryEventType` gains `ai_assigned` and `ai_fallback` (native MySQL
   ENUM alteration).
3. New nullable `detail` JSON column carrying the typed
   `AiRecommendationDetail` (or `AiFallbackDetail`) payload.

Overrides need **nothing new**: reassignment by a human already appends the
existing `reassigned` event (actor, timestamp, previous/new assignee), and
immutability guarantees the earlier `ai_assigned` entry stays untouched —
which *is* FR-010's traceability requirement.

`AiRecommendationDetail` fields: `model`, `recommended_member_id`,
`confidence`, `reasoning`, `ranked_alternatives`, `inputs_summary`
(category name, description excerpt, number of profiles provided). Plain
Team Members / Support members never receive `detail` in API responses
(D6), but see the event itself.

`AiFallbackDetail` fields: `reason` — one of `disabled` (no API key),
`unavailable`, `timeout`, `invalid_response`, `no_active_members`,
`candidate_not_eligible`, `rule_disqualified` (FR-014's reason list),
plus `model` where known.

**Rationale**: The spec's data is inherently historical and append-only —
exactly what `ticket_history` already is (003 research D2). A separate
`ai_recommendations` table would add a second immutable log, a second FK
web, and a join for the same read path; Principle I says no. Two new enum
values keep the existing event-type dispatch intact. JSON detail (rather
than 8 new nullable columns) keeps the table shape stable and the payload
versioned via its own Pydantic models.

**Alternatives considered**:
- *New `ai_recommendations` table + FK from history* — normalized, but duplicates the append-only machinery; rejected (I).
- *System "AI user" row to satisfy non-null `actor_id`* — pollutes the user roster, appears in assignment pickers and role matrices; worse than a nullable column; rejected.
- *8 nullable typed columns* — rigid, next AI payload version forces another migration; JSON with typed schemas is the same discipline used by `skill_profiles.skills`; rejected.

---

## D6 — Who sees the recommendation details? (FR-016/FR-017)

**Decision**: `get_history` returns entries to everyone who can see the
ticket (unchanged 003 rule), but the API layer serializes `detail` **only**
when the viewer is super_admin or the Support Team Leader; for other
viewers `TicketHistoryOut.detail` is `None` (and OpenAPI documents it as
nullable/optional). The frontend shows the recommendation panel only when
`detail` is present.

**Rationale**: Single enforcement point at the serializer edge — no
internal-leak risk through the contract (Constitution IV), no extra
endpoint, and the schema literally cannot express the hidden fields to
unprivileged clients. Matches spec FR-016/FR-017 and the 003 precedent
that visibility is server-enforced.

**Alternatives considered**:
- *Separate endpoint `/tickets/{id}/ai-recommendation` with role gate* — a second request and code path to secure; rejected (I).
- *Hide the entire `ai_assigned` event from non-privileged viewers* — spec says they see "the assignee and standard history"; the event (minus detail) is standard history; rejected.

---

## D7 — What counts as a valid recommendation? (FR-004)

**Decision**: A response is actionable iff: (a) `chat.completions.parse`
returns a valid `RecommendationResponse`; (b) `recommended_member_id` maps
to a user who is currently active and on the Support team (re-checked with
a fresh query inside the assignment lock — membership may change between
API call and assignment, spec edge case); (c) the ticket is still
status=open and unassigned. Any other outcome → `ai_fallback` with the
matching reason (D5 list), never an error to the creator.

**Rationale**: (b) makes "candidate must be an active Support member"
(FR-004/FR-018) a database truth, not a prompt-time promise. (c) is 003's
existing in-lock discipline. Everything else collapses into the one
fallback path, keeping failure handling to a single readable branch (VI).

---

## D8 — Configuration and key handling

**Decision**: New typed settings (Pydantic Settings, `app/core/config.py`):
`openai_api_key: str = ""`, `openai_model: str = "gpt-4.1-mini"`,
`openai_timeout_seconds: float = 10.0`. Empty key ⇒ AI disabled: the
background task records `ai_fallback(reason="disabled")` and exits. Key
comes from the environment only (`.env` is git-ignored; `.env.example`
documents the names).

**Rationale**: Typed settings are a constitution boundary rule. The empty
default means every existing dev/test environment behaves exactly as 003
today until the key is set — zero behavioral surprise, and integration
tests never need live credentials (they stub the adapter anyway).

**Alternatives considered**:
- *Fail loudly at startup when key missing* — would make the AI optional feature break deployments that don't want it; contradicts graceful degradation; rejected.
- *Per-category model routing* — no current requirement; rejected (I, YAGNI; the spec's "configurable rules" hook is FR-006, addressed when rules exist).

---

## D9 — Test strategy without live API calls

**Decision**: `openai_client_adapter` exposes `recommend(...) -> RecommendationResponse`
and raises typed errors (`AiUnavailable`, `AiTimeout`, `AiInvalidResponse`).
Unit and integration tests monkeypatch/override this adapter (FastAPI
dependency or module patch) with stubs returning canned Pydantic instances
or raising each typed error. The frontend tests stub the API layer as
already established. One integration test proves Principle VII
auditability end to end: AI assigns → leader reassigns → history shows
`ai_assigned` (detail intact) followed by `reassigned`, and rejects any
mutation of the AI entry.

**Rationale**: Deterministic, fast, offline CI; every FR (success, each
failure reason, race, visibility, override audit) maps to a named test —
Principle III, and the constitution's extra AI-feature requirement.

**Alternatives considered**: recorded HTTP fixtures (vcr-style) — brittle
against SDK version changes; a live-call smoke test — non-deterministic
and costs money in CI; both rejected in favor of the typed adapter seam.

---

## Open questions

None — all spec `[NEEDS CLARIFICATION]` items were resolved during
`/speckit-specify`; D1–D9 resolve every design unknown.
