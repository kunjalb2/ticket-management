# Quickstart: Assistant Smart Drafting & UI Polish

Feature: 014-assistant-smart-drafting | Date: 2026-12-10

Validation guide for the smart-drafting behavior and the assistant page UI
uplift. Prerequisites and setup are shared with feature 013 — see
`specs/013-ticket-assistant/quickstart.md` for the full backend/frontend/env
bootstrap; the essentials:

```bash
# Backend (needs MySQL 8 on localhost:3306, OPENAI_API_KEY in backend/.env)
cd backend
.venv/Scripts/alembic upgrade head
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000

# Frontend (second terminal)
cd frontend
npm run dev        # http://localhost:5173 — /assistant
```

Sign in as any role, with at least one **active** category that plausibly
matches a login/access issue (e.g., "IT Support") — seed via the categories
page or `scripts/seed_ai_demo_data.sql` if needed.

## Automated validation

```bash
cd backend
.venv/Scripts/python -m pytest tests/unit/test_assistant_tools.py tests/unit/test_assistant_service.py tests/integration/test_assistant_api.py
cd ../frontend
npm run test
```

The regression test for the filed bug lives in
`tests/integration/test_assistant_api.py`: a single scripted-adapter prompt
("raise a new ticket as I am unable to login to client crm even if connected
to VPN") must produce a complete pending draft (critical priority, matched
category) with no clarifying question in the assistant reply.

## Scenario 1 — One-prompt ticket draft (the filed bug)  [SC-001]

1. Open `/assistant`, start a new conversation.
2. Send exactly: `raise a new ticket as I am unable to login to client crm even if connected to VPN`
3. **Expect**: a single assistant reply presenting a ready-to-confirm draft —
   composed description, an existing active category matching a login/IT
   issue, priority **critical** — rendered as a confirmation card with every
   field shown. **No** question about category or priority.
4. Click **Confirm** on the card (or type "yes").
5. **Expect**: "Done — created ticket #N (status: …)" and the ticket exists
   on the tickets list with exactly the confirmed category/priority,
   indistinguishable from a form-created one.

## Scenario 2 — Inference is proportional, not blanket-critical

1. Send: `please raise a ticket, my printer is offline again`
2. **Expect**: complete draft with low/medium priority (not critical), no
   clarifying question.

## Scenario 3 — Explicit values win  [FR-005]

1. Send: `create a low priority ticket in the Software category about a report export failing`
2. **Expect**: draft uses Software category and low priority verbatim.

## Scenario 4 — Comment drafting from context  [FR-007/FR-008]

1. Ask about a specific visible ticket (e.g., "what's the status of ticket 42?").
2. Then send: `post a comment saying I restarted the VPN and it still fails`
3. **Expect**: comment draft targeting ticket 42 — no "which ticket?" question.
4. Click **Cancel**: expect the draft dropped **without a model delay**
   (immediate "dropped" reply), and no comment posted.
5. Re-request, then click **Confirm**: comment appears on the ticket with
   correct author and notifications, identical to composer behavior.

## Scenario 5 — Correction re-confirms  [FR-012]

1. After any ticket draft, type: `change priority to high`
2. **Expect**: updated draft shown again, awaiting fresh confirmation;
   nothing written until you confirm.

## Scenario 6 — UI uplift  [FR-015–FR-019]

- Distinct user/assistant bubbles with timestamps; thread auto-scrolls to
  the newest message.
- Working indicator ("Thinking…") while an answer is prepared; page stays
  responsive.
- Empty conversation shows an example-prompt state; clicking a chip sends it.
- Confirmation card lists every draft field with working Confirm/Cancel.
- Refresh the browser mid-conversation: the thread and pending card persist
  (server-stored, unchanged guarantee).
