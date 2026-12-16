# Quickstart: Escalation Risk Flags (feature 016) — Validation Guide

End-to-end scenarios proving the feature works. Details live in
[data-model.md](./data-model.md) and [contracts/escalation-api.md](./contracts/escalation-api.md);
implementation belongs to `tasks.md` (Phase 2).

## Prerequisites

```bash
# Backend venv + deps + migrations (from repo root)
cd backend
.venv/Scripts/pip install -e .
.venv/Scripts/alembic upgrade head          # applies 0010 (two new tables + ENUM widen)

# MySQL 8 on localhost:3306 (root, no password) for the test DB
# Optional AI: put OPENAI_API_KEY in backend/.env (empty key = rule_based degradation)
```

## Automated validation (primary)

```bash
cd backend
.venv/Scripts/python -m pytest tests/unit/test_escalation_service.py \
                              tests/integration/test_escalation_api.py -v
.venv/Scripts/python -m pytest                # full suite (known pre-existing failures per CLAUDE.md)
.venv/Scripts/python -m mypy app              # strict gate

cd ../frontend
npm run test                                  # vitest incl. new escalation components
npx tsc --noEmit                              # strict gate
```

Tests must have been written **before** implementation (constitution III) and
must include, per Principle VII: a test proving an applied escalation writes
the audit record with recommendation + decision + final value, and a test
proving a cancelled confirmation writes nothing.

## Manual end-to-end walk

1. **Seed the scenario** — backend up on :8000, bootstrapped admin
   (`scripts/create_initial_admin.py`, see CLAUDE.md). Create via API or UI:
   - Team "Support" with a Team Leader (viewer), a Team Member (creator), and a
     Support assignee.
   - Ticket A: medium priority, `in_progress`, created ~11 days ago, no
     comments, no activity in the last 11 days → must flag **staleness** with
     suggested priority `high`.
   - Ticket B: low priority, `open`, created 2 days ago, with a creator
     `is_question` comment and no later assignee reply → must flag
     **unanswered_question** as the primary reason.
   - Ticket C: critical priority, stale beyond threshold → flagged with
     **no** `suggested_priority` (edge case).
   - Ticket D: `done` (terminal) → never flagged.
   - Ticket E: same shape as A but created by a member of a team the viewer
     does not lead → must NOT appear for the viewer (scope, US1-4).

2. **Leader views the dashboard** (`http://localhost:5173/` as the Team
   Leader): the Escalation Risk section lists A (staleness reason + "raise to
   high"), B (unanswered question named as primary reason), C (reason only, no
   suggestion) — never D or E. Summary strip shows `active=3, applied=0,
   dismissed=0`. Needs Attention gains an "At-risk tickets" item with count 3.

3. **Degradation** — remove `OPENAI_API_KEY` from `backend/.env`, restart:
   same flags appear with template reason text, `rationale` absent,
   calm in-section note (never an error banner); dashboard loads identically
   otherwise (SC-003/US1-5). Restore afterwards.

4. **Confirm an escalation** (US2) — on flag A click escalate → confirmation
   modal appears → confirm:
   - Ticket A's priority is now `high` (ticket detail + list).
   - Ticket A's history contains a `priority_changed` event with the leader as
     actor.
   - Summary now shows `applied=1`; the audit record holds the original
     recommendation (reason, suggested `high`, evaluation layer, model) beside
     the final value `high`.
   - Flag A disappears (11-day staleness reset by the new activity).

5. **Cancel leaves nothing** (US2-3) — open the modal for flag B, close/cancel:
   ticket unchanged, no history row, no audit record, summary unchanged.

6. **Dismiss a flag** (US3) — dismiss flag B → it disappears; reload → still
   gone while the same question stays unanswered; summary `dismissed=1`.
   Post a new unanswered question on B as the creator → fresh flag reappears
   (new fingerprint, US3-2).

7. **Forbidden actors** (US2-5/FR-008) — as a Team Member: the section is not
   rendered, and direct `GET/POST /api/escalation-flags…` calls return 403.
   As a leader of a different team: flag E's ticket id in the escalate/dismiss
   path is indistinguishable from a nonexistent ticket.

8. **Docker parity** (optional) — `docker compose up -d --build`; repeat steps
   2–6 at `http://localhost:8080` (startup migrations apply `0010`).

## Expected outcomes checklist

- [ ] All new backend tests green; mypy strict clean.
- [ ] Frontend tests green; `tsc --noEmit` clean.
- [ ] `GET /api/escalation-flags` returns 200 with correctly scoped flags; member gets 403.
- [ ] Degraded provider ⇒ HTTP 200, `evaluation.layer="rule_based"` + machine-readable reason, calm UI.
- [ ] Confirmed escalation changes priority, writes `priority_changed` history + audit record (recommendation + decision + final value).
- [ ] Cancelled confirmation writes nothing anywhere.
- [ ] Dismissal hides the flag for the same fingerprint only; a new occurrence re-surfaces.
- [ ] Team Member UI is byte-identical to before (SC-005).
