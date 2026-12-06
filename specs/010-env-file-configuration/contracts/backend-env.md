# Contract: Backend Environment File (`backend/.env`)

**Consumed by**: `app.core.config.Settings` (Pydantic v2) at process start.
**Contract stability**: setting names and types are the contract; consumers
(services, routers) may not add reads of raw env vars elsewhere — all
settings access goes through `Settings`/`get_settings()`.

## Syntax

- `KEY=value` per line; `#` comments; blank lines ignored
  (`python-dotenv`/`pydantic-settings` standard).
- Keys are case-insensitive against `Settings` field names.

## Keys, types, defaults

See the backend table in [../data-model.md](../data-model.md) — it is
normative. Defaults listed there are the in-code safe defaults and MUST
equal today's effective values (FR-013: zero behavioral change when the
file matches the defaults).

## Precedence (normative)

1. Real environment variable (`DATABASE_URL=...` in the shell)
2. `backend/.env`
3. In-code safe default

A missing or partial file is valid (FR-009). A malformed typed value MUST
fail process startup with an error naming the setting (FR-010).

## Secret rule (normative)

`OPENAI_API_KEY` (or any future secret) MUST appear only in a personal,
git-ignored `.env` — never in source, never in a committed file (FR-004,
FR-005). Empty string is the defined "AI disabled" sentinel (FR-011).

## Committed companions

- `backend/.env.example` — every key above with placeholder values and
  comments; the documentation surface for discoverability (SC-005).
- `backend/.env.testing` — see [test-env.md](test-env.md).

## Behavioral invariants consumers rely on

- `get_settings()` remains the single accessor (cached); no new config
  pathways.
- Empty `OPENAI_API_KEY` ⇒ feature-004 disabled behavior: every
  assignment-stage ticket records an `ai_fallback` history entry, reason
  "disabled"; no exception escapes `run_for_ticket`.
