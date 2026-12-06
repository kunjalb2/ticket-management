# Quickstart: Validating Environment File Configuration (010)

End-to-end validation that configuration now lives in env files. Run from
the repo root unless paths say otherwise. Prereqs: MySQL 8 on
localhost:3306 (`root`, no password), backend venv installed
(`backend/.venv/Scripts/pip install -e .` — see CLAUDE.md note about the
Windows-style `Scripts/` layout), frontend `npm install` done.

## 0. Automated checks (Constitution III gates)

```bash
cd backend && .venv/Scripts/python -m pytest tests/unit/test_config.py -v
cd backend && .venv/Scripts/python -m pytest            # full suite vs .env.testing
cd backend && .venv/Scripts/python -m mypy app
cd frontend && npm run test && npx tsc --noEmit
```

Expected: all green. `test_config.py` covers: no credential-shaped string in
`app/core/config.py` (FR-004 regression), precedence env var > `.env` >
default (FR-008), malformed value fails fast naming the setting (FR-010),
partial file falls back to defaults (FR-009), `.env.testing` loads with
`override=False` (FR-007).

## 1. Backend reads `.env` (Story 1)

1. Confirm `backend/.env` exists with today's values (from
   [contracts/backend-env.md](contracts/backend-env.md)).
2. Start backend:
   `cd backend && .venv/Scripts/python -m uvicorn app.main:app --reload --port 8000`
   Expected: boots, connects to `ticket_management` (same as before — no
   behavioral delta).
3. Edit one value in `backend/.env` (e.g. `SESSION_TTL_DAYS=1`), restart.
   Expected: login cookie `max_age` becomes 1 day (check in browser devtools
   or via `/api/auth/login` response cookie). Revert.
4. Precedence: with the backend stopped,
   `DATABASE_URL=mysql+asyncmy://root:@localhost:3306/other_db` in the shell
   then start — startup attempts `other_db`, proving env var > file
   (FR-008). Expected failure mode: connection error naming `other_db`.

## 2. Malformed value fails fast (FR-010)

Set `SESSION_TTL_DAYS=seven` in `backend/.env`, start backend. Expected:
startup aborts with a validation error naming `session_ttl_days` — **not** a
silent default. Revert.

## 3. Secret-free source (Story 2, SC-002)

```bash
grep -rn "sk-" backend/app backend/scripts frontend/src frontend/*.ts 2>/dev/null
git check-ignore backend/.env frontend/.env && echo "personal env files ignored"
git check-ignore backend/.env.example backend/.env.testing frontend/.env.example \
  || echo "templates committed"
```

Expected: no credential hits in source; personal files ignored; templates
not ignored. (Templates contain only placeholders per
[contracts/backend-env.md](contracts/backend-env.md).)

## 4. AI disabled-degradation parity (FR-011)

With `OPENAI_API_KEY=` empty in `backend/.env`: create + approve a ticket
(see `scripts/quickstart_003_walk.py` for the flow). Expected: ticket gets
an `ai_fallback` history entry with reason "disabled"; no error surfaces —
identical to feature-004's documented disabled behavior. (For the full AI
path, put a real key in `backend/.env` only.)

## 5. Tests run from `.env.testing` alone (Story 3, SC-003)

```bash
mv backend/.env /tmp/backend.env.bak        # hide personal file
cd backend && .venv/Scripts/python -m pytest
mv /tmp/backend.env.bak backend/.env
```

Expected: full suite green, targeting `ticket_management_test` (watch the
session-scoped fixture output / run `SHOW DATABASES` mid-run to confirm the
test DB is used and the dev DB is untouched).

## 6. Frontend env file (Story 1, frontend half)

1. Confirm `frontend/.env` exists (see
   [contracts/frontend-env.md](contracts/frontend-env.md)).
2. `cd frontend && npm run dev` — expected: proxy target `http://localhost:8000`
   (default), app same-origin API calls as today.
3. Change `VITE_API_PROXY_TARGET=http://localhost:9999` in `frontend/.env`,
   restart — expected: `/api` requests proxy to :9999 (connection refused
   there proves the file was read). Revert.
4. Optional: set `VITE_API_BASE_URL=http://localhost:8000`, rebuild —
   expected: API calls go absolute to :8000 in the built bundle.

## 7. New-contributor path (Story 4, SC-004)

On a fresh clone: copy both `.env.example` files to `.env`, fill values by
comment alone, follow README startup steps. Expected: both tiers start;
every template key is accepted and none is ignored (SC-005; automated
check: diff template keys against the registry in
[../data-model.md](../data-model.md)).

## Done when

- [ ] All step-0 gates green
- [ ] Steps 1–7 observed outcomes match
- [ ] `git status` shows: `backend/.env`, `frontend/.env` untracked/ignored;
      `.env.example` ×2, `.env.testing`, `config.py`, `vite.config.ts`,
      `client.ts`, `vite-env.d.ts`, `conftest.py`, `.gitignore` modified/added
