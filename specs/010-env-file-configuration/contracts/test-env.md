# Contract: Test Environment File (`backend/.env.testing`)

**Consumed by**: `backend/tests/conftest.py` via
`dotenv.load_dotenv(".env.testing", override=False)` at import time, before
any `get_settings()` call (research D1). The file is committed — therefore
it MUST NOT contain secrets, ever (spec assumption; FR-005).

## Contents (complete — nothing else belongs in this file)

```dotenv
# Test rig configuration — committed, so NO secrets here.
# Applied without overriding real environment variables (env vars win).

TEST_DATABASE_URL=mysql+asyncmy://root:@localhost:3306/ticket_management_test
OPENAI_API_KEY=
```

`OPENAI_API_KEY` is intentionally empty: AI assignment runs in its
"disabled" mode during tests (`ai_fallback`, reason "disabled" — FR-011),
matching how the suite behaves today once the hardcoded default key is
removed (research D5).

## Semantics (normative)

- `DATABASE_URL` MUST NOT appear here — the suite must never be able to
  target the dev database via this file (research D2).
- `override=False` ⇒ real environment variables win over this file (FR-008)
  ⇒ a developer's personal `backend/.env` cannot leak settings into a test
  run, because values loaded from here become environment variables that
  Pydantic Settings reads ahead of any `.env` file.
- Omitted keys fall back to in-code safe defaults (FR-009 exercised in the
  live rig: `OPENAI_MODEL`, `OPENAI_TIMEOUT_SECONDS`, session/lockout
  settings are deliberately absent).
- Running the suite requires MySQL 8 on localhost:3306 (`root`, no
  password) — the file encodes that established configuration; changing the
  file changes where tests run, nothing else.

## Verification obligations (test-first, Constitution III)

- Suite passes with only `.env.testing` present and **no** `backend/.env`
  (SC-003) — CI-style run.
- Suite targets the database declared in this file, not the developer's
  `DATABASE_URL` (spec story 3, scenario 3).
