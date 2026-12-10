# Quickstart: Ticket Assistant (feature 013)

End-to-end validation guide. Prerequisites and setup follow the repo's
standard flow (see root `CLAUDE.md`); this file adds only what is specific
to the assistant.

## Prerequisites

- Backend venv ready, MySQL 8 on localhost:3306, migrations applied:
  ```bash
  cd backend
  .venv/bin/alembic upgrade head        # includes 0008_assistant_conversation
  ```
- A signed-in user (bootstrap the admin per CLAUDE.md, or use any seeded user).
- To exercise the AI flow: `OPENAI_API_KEY` set in `backend/.env` (reuses the
  feature-004 key; empty key = assistant shows "unavailable" — that state is
  itself a testable scenario, FR-019).

## Run the stack

```bash
cd backend && .venv/bin/python -m uvicorn app.main:app --reload --port 8000
cd frontend && npm run dev              # http://localhost:5173
```

## Validation scenarios

### 1. Routed, refresh-safe view (Principle VIII / FR-006, FR-008)

1. Sign in, click "Assistant" in the navigation → URL is `/assistant`.
2. Send "hi" → assistant replies.
3. Refresh the browser → the same thread re-renders (server-stored).
4. Open `/assistant` directly by URL signed out → redirected to sign-in.

### 2. Status question (Story 1 / FR-010)

1. Ask: "What is the status of ticket <id>?" for a ticket the user can view.
2. Expected: status/assignee/priority match the ticket detail page.

### 3. Permission parity (Story 1 acceptance 2 / FR-002)

1. As a Team Member, ask about a ticket raised outside their visibility.
2. Expected: assistant declines without revealing any ticket detail.

### 4. Find tickets (Story 2 / FR-011)

Ask "show my open tickets" → results match the ticket list filtered the same
way for the same user.

### 5. Create a ticket with confirmation (Story 4 / FR-014–FR-016)

1. "Create a ticket for a broken printer in the front office."
2. Expected: assistant asks for any missing required fields, then shows a
   draft summary card (exact content) and waits.
3. Reply "no" first, then re-request and reply "yes" → ticket created via
   the same path as the form; check `/tickets` and the ticket's history.
4. Interleave an unrelated question after a draft summary, then say "yes"
   → nothing is written (voided draft, research D3).

### 6. Comment with confirmation (Story 5 / FR-017)

1. "Post a comment on ticket <id> saying the fix is deployed."
2. Confirm → comment appears in the thread authored by the user, assignee
   notification fires identically to the composer, history shows `commented`.

### 7. Notifications (Story 3 / FR-012)

Ask "any unread notifications?" → unread count and summaries match
`/notifications`.

### 8. Degradation (FR-019)

1. Remove `OPENAI_API_KEY` from `backend/.env`, restart the backend.
2. Sending a message → clear "assistant unavailable" state; everything else
   in the app works unchanged; stored history still loads.

### 9. Rate limit (FR-022)

Send >10 messages within a minute → the 11th gets an explicit
"please wait and retry" response; the assistant works again after the
window passes.

### 10. New conversation (FR-009)

Click "New conversation" → thread empties; old messages are gone
server-side (hard delete) — verify via a fresh `GET /api/assistant/messages`.

## Automated gates

```bash
cd backend
.venv/bin/python -m pytest tests/unit/test_assistant_service.py \
                            tests/unit/test_assistant_tools.py \
                            tests/integration/test_assistant_api.py
.venv/bin/python -m mypy app
cd ../frontend
npm run generate-api        # after backend restart, contract sync (constitution IV)
npx tsc --noEmit && npm run test
```

Expected: all assistant tests green; mypy and `tsc --noEmit` clean; the
known pre-existing failures listed in CLAUDE.md are unrelated to 013.
