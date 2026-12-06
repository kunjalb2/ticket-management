# Quickstart: AI-Based Ticket Assignment

**Feature**: `004-ai-ticket-assignment`

Validation scenarios proving the spec end to end. Field references point at
[spec.md](./spec.md) (FR-x/SC-x); payload shapes at [contracts/api.md](./contracts/api.md);
schema details at [data-model.md](./data-model.md).

## Prerequisites

- Backend running (MySQL 8 + `uvicorn app.main:app` in `backend/`),
  migrations applied through `0004` (`alembic upgrade head`).
- One Super Admin, one Support Team Leader (leading the team named
  "Support"), ≥2 active Support Team members **with distinct skill
  profiles** (001/003 flows), one plain Team Member.
- AI configuration (backend `.env`, documented in `.env.example`):
  `OPENAI_API_KEY`, optional `OPENAI_MODEL` (default `gpt-4.1-mini`),
  optional `OPENAI_TIMEOUT_SECONDS` (default 10).
  An empty key ⇒ AI disabled ⇒ every ticket behaves exactly as 003
  (research D8).

## Scenario A — Offline proof (CI-safe, no API key needed)

The integration suite stubs the AI adapter (research D9); it proves every
FR without spending tokens:

```bash
cd backend
pytest tests/unit/test_ai_assignment_service.py        # validation + fallback rules
pytest tests/unit/test_openai_client_adapter.py        # success/timeout/error mapping
pytest tests/integration/test_ai_assignment.py         # SC-001, SC-003 journeys, FR-016/017 visibility
pytest tests/integration/test_ai_override_audit.py     # Principle VII override auditability
```

Expected: all green. The override-audit test fails if an override ever
replaces or hides the original `ai_assigned` entry; the visibility test
fails if `detail` reaches a non-privileged viewer.

## Scenario B — SC-001: matching description auto-assigns (live key)

1. Ensure member **Sam** (id from `GET /api/users`) has a profile with
   skills like `["mysql","performance"]`, and member **Alex** has
   `["ui","css"]`.
2. As the Team Member, `POST /api/tickets` with the "Bug" category
   (approval not required) and description: *"Production MySQL queries
   time out after the deploy; need performance troubleshooting."*
3. Expect: the create response returns immediately with `status: "open"`,
   `assigned_to: null`.
4. Within ~10s: `GET /api/tickets/{id}` shows `assigned_to` = **Sam**.
5. As the Support Team Leader (or Super Admin):
   `GET /api/tickets/{id}/history` → an `ai_assigned` entry with
   `actor: null`, `new_assignee` = Sam, and `detail` containing the model,
   confidence, reasoning, alternatives, and `inputs_summary`.

Pass = auto-assignment with reasoning visible to the Leader (SC-001,
SC-002) while the plain Team Member sees the same entry with
`detail: null` (FR-017).

## Scenario C — SC-003/SC-006: API failure falls back to manual

Simulate an outage by pointing the backend at an unreachable endpoint
(e.g. set `OPENAI_BASE_URL=http://127.0.0.1:9` for one restart, or use a
deliberately invalid key ⇒ `unavailable`) and create another matching
ticket. Alternatively set the timeout to `0.1` to force `timeout`.

1. `POST /api/tickets` as in Scenario B — the creator still gets a normal
   success response (FR-015).
2. `GET /api/tickets/{id}`: `status: "open"`, `assigned_to: null` — and
   assignable: the Super Admin can `POST /api/tickets/{id}/assign` to any
   active Support member exactly as in 003.
3. `GET /api/tickets/{id}/history` shows the creation entry plus an
   `ai_fallback` entry whose `detail.reason` is `unavailable`/`timeout`.

Pass = ticket reaches the assignment stage and completes via manual
assignment; nothing blocked, nothing lost (SC-003, SC-006). Restore the
real key afterwards.

## Scenario D — Override traceability (Principle VII / FR-010, FR-011)

1. Take the ticket from Scenario B (AI-assigned to Sam).
2. As the Support Team Leader, `POST /api/tickets/{id}/assign` with
   member **Alex** (the 003 reassignment endpoint — no new API).
3. `GET /api/tickets/{id}/history` must show, in order: the untouched
   `ai_assigned` entry (detail intact) **followed by** a `reassigned`
   entry with the Leader as actor, previous assignee Sam, new assignee
   Alex.
4. Confirm no endpoint offers any way to edit or delete either entry
   (immutability as in 003).

Pass = override recorded alongside the original recommendation (SC-004).

## Smoke checklist

- [ ] Migration: `alembic upgrade head` then `alembic downgrade -1` then
      `upgrade head` — all clean (Constitution V gate).
- [ ] Type gates: `mypy` (backend, strict) and `npm run build`
      (`tsc --noEmit`) clean.
- [ ] Empty-key behavior: with `OPENAI_API_KEY` unset, creating a ticket
      produces only an `ai_fallback(reason="disabled")` entry — dev/test
      environments are unchanged from 003 (research D8).
- [ ] `npm run generate-api` picks up `detail` + new event types with no
      hand-edited types (Constitution II/IV).
