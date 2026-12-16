# Quickstart: Validating AI Triage Suggestions (feature 015)

Validation guide proving the feature end-to-end. Implementation details live in [data-model.md](./data-model.md), [contracts/triage-api.md](./contracts/triage-api.md), and `tasks.md`.

## Prerequisites

- MySQL 8 on localhost:3306 (`root`, no password)
- Backend venv installed (`cd backend && .venv/Scripts/pip install -e .`)
- Migrations applied: `.venv/Scripts/alembic upgrade head` (brings the DB to `0009`)
- Bootstrap a Super Admin and seed basic teams/categories:

```bash
cd backend
INITIAL_ADMIN_NAME="System Admin" INITIAL_ADMIN_EMAIL=admin@ticket.local \
INITIAL_ADMIN_PASSWORD=change-me-please .venv/Scripts/python scripts/create_initial_admin.py
```

- **AI configured (optional)**: put a real `OPENAI_API_KEY` in `backend/.env` for the live-suggestion scenario. An empty key exercises the degradation path — every scenario below is meaningful either way.
- Frontend deps: `cd frontend && npm install`

## Run

```bash
# terminal 1
cd backend && .venv/Scripts/python -m uvicorn app.main:app --reload --port 8000
# terminal 2
cd frontend && npm run dev        # http://localhost:5173
```

## Scenarios

### S1 — Suggest → Apply → submit (US1 happy path; needs real API key)

1. Sign in as a Team Member; open `/tickets/new`.
2. Type a description (≥ 20 chars), e.g. "VPN drops every time I connect from home since this morning; cannot reach any internal tools."
3. Click **Suggest fields**. **Expect**: a suggestion strip with category (from the active list), optional priority, a one-line summary, and a brief rationale — well within a few seconds.
4. Click **Apply**. **Expect**: category (and priority if suggested) pre-filled; **every field remains editable**.
5. Change the category, then submit. **Expect**: normal creation flow → redirect to the ticket detail; final values are the ones you set, not the strip's originals (US1-4).

### S2 — Dismiss leaves the form untouched (US1-3)

Request a suggestion, click the strip's dismiss control. **Expect**: strip disappears, no field changed, no further requests fire until you click "Suggest fields" again. Submit the ticket — creation behaves exactly as without the feature (US1-5).

### S3 — Graceful degradation (US2; empty `OPENAI_API_KEY`)

With no key configured (or the key removed + backend restarted): request a suggestion. **Expect**: a calm no-suggestion state (unobtrusive "no suggestion available" — no red error, form fully usable), and ticket creation unaffected (SC-004). Repeat with a description under 20 characters: **Expect**: the same calm outcome (declined before any AI call — verifiable in server logs / no AI traffic).

### S4 — Suggestion never writes server-side (FR-004)

Request a suggestion and click Apply; do **not** submit. **Expect**: no new ticket rows, no `triage_suggestion_outcomes` rows (check via S6's SQL), nothing in ticket history. Suggest/Apply touch only client state.

### S5 — Audit trail (US3; leader view)

Create tickets exercising each classification: (a) apply + submit unchanged → *applied*; (b) apply, change category, submit → *overridden*; (c) show a strip, ignore it, submit own values → *unused*; (d) dismiss a strip and submit → **no** record.

```sql
-- verify: one immutable row per suggestion-led ticket, none for dismissed
SELECT t.id, o.applied, o.suggested_category_id, t.category_id, o.suggested_priority, t.priority, o.model
FROM triage_suggestion_outcomes o JOIN tickets t ON t.id = o.ticket_id;
```

Sign in as a Team Leader → open the triage insights view (leader-only surface from US4). **Expect**: applied/overridden/unused counts matching your S5 tickets in scope; repeated override pairs visible in the category-override breakdown. Sign in as a plain Team Member → insights are inaccessible (403 / no entry point) (US4-3).

### S6 — Repeat requests & late responses (FR-013)

Request a suggestion, then immediately request again. **Expect**: only the latest strip renders; the earlier response never flashes. Submit while a request is in flight: **Expect**: the late response is discarded silently, ticket creation normal.

## Automated gates (the real validation)

```bash
cd backend
.venv/Scripts/python -m pytest tests/unit/test_triage_service.py        # matching, degradation, classification
.venv/Scripts/python -m pytest tests/integration/test_triage_suggestions.py   # all endpoints, happy + error paths
.venv/Scripts/python -m mypy app                                        # strict, clean
cd ../frontend
npm run generate-api                                                    # after backend restart, reflect new schema
npx tsc --noEmit                                                        # strict, clean
npm run test                                                            # strip apply/dismiss component tests
```

Principle VII gate: integration tests must include a case proving the override path is auditable (original recommendation + human decision present on the row after an applied-then-overridden creation).
