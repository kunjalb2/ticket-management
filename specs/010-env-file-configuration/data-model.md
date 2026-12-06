# Data Model: Environment File Configuration (010)

This feature introduces no database entities and no schema changes — no
Alembic migration ships. The "data" of this feature is the **setting
registry**: every named, typed configuration value the two tiers read, where
it may be declared, its safe default, and its precedence. The registry below
is the authoritative list that `.env.example` / `.env.testing` / frontend
templates must cover completely (SC-005: no drift in either direction).

## Setting Registry

### Backend (`backend/.env`, keys match Pydantic Settings field names, case-insensitive)

| Setting | Type | Safe default | Meaning | Notes |
|---|---|---|---|---|
| `DATABASE_URL` | str (connection URL) | `mysql+asyncmy://root:@localhost:3306/ticket_management` | Dev/main database | Never set in `.env.testing` (tests must not touch dev DB) |
| `TEST_DATABASE_URL` | str (connection URL) | `mysql+asyncmy://root:@localhost:3306/ticket_management_test` | Throwaway test database | Set in `.env.testing`; created/dropped by the test rig |
| `SESSION_TTL_DAYS` | int | `7` | Cookie session lifetime | |
| `LOCKOUT_THRESHOLD` | int | `5` | Failed logins before lockout | |
| `LOCKOUT_WINDOW_MINUTES` | int | `15` | Lockout counting window | |
| `COOKIE_SECURE` | bool | `False` | Secure cookie flag | `true` behind TLS |
| `SKILL_TAG_MAX` | int | `20` | Max skill tags per profile | |
| `OPENAI_API_KEY` | str (secret) | `""` (changed from hardcoded live key) | AI assignment credential | Empty ⇒ AI flow disabled, `ai_fallback` recorded (FR-004, FR-011). **NEVER in a committed file** |
| `OPENAI_MODEL` | str | `gpt-4.1-mini` | Model for structured recommendation | |
| `OPENAI_TIMEOUT_SECONDS` | float | `10.0` | Bounded AI call time | |

### Frontend (`frontend/.env`, keys must be `VITE_`-prefixed to reach app code)

| Setting | Type | Safe default | Meaning | Notes |
|---|---|---|---|---|
| `VITE_API_BASE_URL` | string (URL or empty) | `""` (same-origin) | Base URL for API calls in app code | Baked at build/dev start (FR-012); typed on `ImportMetaEnv` |
| `VITE_API_PROXY_TARGET` | string (URL) | `http://localhost:8000` | Dev-server `/api` proxy target | Dev only, read via `loadEnv` in `vite.config.ts`; unused in production builds |

### Validation rules (from spec FRs)

- **Malformed type** (e.g. `SESSION_TTL_DAYS=seven`): fail-fast at startup,
  error names the setting (FR-010) — enforced by typed parsing; no silent
  coercion beyond Pydantic's standard strict-for-env semantics.
- **Missing/partial files**: valid; safe defaults apply per omitted key
  (FR-009). A missing file entirely is not an error.
- **Precedence** (FR-008): real environment variable **>** tier env file
  **>** in-code safe default. For test runs, `.env.testing` is applied as
  environment variables *without overriding existing ones*
  (`override=False`), so real env vars still win over it (research D1).

## File entities and their relationships

```text
in-code safe defaults (Settings field defaults)
        ▲ overridden by
backend/.env        (personal, git-ignored)      frontend/.env   (personal, git-ignored)
        ▲ env vars beat file values (test runs)
backend/.env.testing (committed, no secrets)
        documented by
backend/.env.example / frontend/.env.example (committed placeholders)
```

- **Personal env file** (per tier): 1 file, git-ignored, may contain
  secrets. Never committed.
- **Test env file**: 1 file, committed, no secrets, only settings the test
  rig depends on (research D2).
- **Example template** (per tier): committed, every registry key listed
  (backend: all 10; frontend: both), placeholder values, explanatory
  comments.
- **State transitions**: none (static configuration).
