# Research: Environment File Configuration (010)

All spec-level questions were resolved during `/speckit-specify` (no
NEEDS CLARIFICATION markers). This file records the design decisions made
while grounding the plan in the actual codebase. Verified against the tree on
2026-12-06.

## D1 — How `.env.testing` reaches the test rig without touching app code

**Decision**: `tests/conftest.py` loads `backend/.env.testing` via
`dotenv.load_dotenv(..., override=False)` at module import, *before* the
first `get_settings()` call, and `get_settings()`'s cached `Settings` is
built as today.

**Rationale**:
- `python-dotenv` is already installed (it ships as a dependency of
  `pydantic-settings`; verified in `backend/.venv/.../site-packages`) →
  zero new dependencies (Constitution I).
- `load_dotenv(..., override=False)` sets real environment variables from
  `.env.testing` **only when not already set**, which gives exactly the
  precedence the spec requires (FR-008: real env var wins). Pydantic
  Settings reads real env vars ahead of `.env` files, so a developer's
  personal `backend/.env` can never leak values *into* a test run that
  `.env.testing` defines (FR-007 / spec scenario 3) — env vars set by
  load_dotenv beat the `.env` file inside Settings.
- Keeps `app/core/config.py` untouched by test concerns: no `env_file`
  branching, no second Settings class (Constitution I, VI).

**Alternatives considered**:
- `Settings(_env_file=".env.testing")` in conftest + cache-swap: works, but
  means the app under test may hold a *different* Settings object than the
  fixtures (two config paths), and requires clearing the `lru_cache` seam —
  more moving parts.
- A second `SettingsTest(Settings)` subclass: speculative generality; no
  added type safety (rejected per Constitution I).
- Requiring `TEST_DATABASE_URL` exported in CI shells: fragile, exactly the
  "buried in shell setup" problem the spec removes.

**Edge noted**: `get_settings()` is `lru_cache`d; conftest imports before the
app builds its engine, and integration tests already rebind seams where
needed. Any ordering-sensitive unit test will `cache_clear()` (task-level
detail).

## D2 — Which settings `.env.testing` contains

**Decision**: exactly the two values the test rig depends on, mirroring
today's defaults:

- `DATABASE_URL` is **deliberately omitted** — tests must never target the
  dev database; only `TEST_DATABASE_URL` is set (to
  `mysql+asyncmy://root:@localhost:3306/ticket_management_test`, identical to
  the current in-code default in `app/core/config.py`).
- `OPENAI_API_KEY=` (empty → AI flow "disabled", `ai_fallback` fallback
  preserved — FR-011; tests today already run keyless since the in-code
  default is only consulted when no key is supplied... the hardcoded key
  makes this currently *untrue*, which removing the default fixes).
- `OPENAI_TIMEOUT_SECONDS` / `OPENAI_MODEL` omitted → safe defaults apply
  (proves FR-009 partial-file behavior in the real rig).

**Rationale**: smallest file that reproduces the established test
configuration; committed-safe (no secrets) per spec assumption.

## D3 — Frontend env mechanics

**Decision**: two typed Vite env variables, both optional with current
behavior as default:

- `VITE_API_PROXY_TARGET` (dev-server only): target of the `/api` proxy in
  `vite.config.ts`, read with `loadEnv(mode, ...)`; default
  `http://localhost:8000`.
- `VITE_API_BASE_URL` (app code): base URL passed to `createClient` in
  `src/api/client.ts`; default `""` (same-origin, identical to today since
  `openapi-fetch` currently receives no `baseUrl`).

Typing: declare both on `ImportMetaEnv` in `src/vite-env.d.ts` as
`string | undefined` — Constitution II compliance; no `any`, no `as`
casts beyond the standard Vite env boundary.

**Rationale**: the frontend currently has exactly one environment-specific
value (the hardcoded proxy target `http://localhost:8000` in
`vite.config.ts:11`); the client uses same-origin relative paths. Two
variables keep dev-proxy concerns (Vite-only) separate from app-runtime
concerns (build-baked). FR-012 (build-time fixed, independent of backend
env) holds because Vite env vars are statically inlined at build/dev start.

**Alternatives considered**:
- One variable for both: conflates dev-server config with app runtime
  config; breaks when the frontend is served from a different origin than
  the proxy host.
- `import.meta.env` access without typing: violates Constitution II.
- Runtime config endpoint served by the backend: violates FR-012 and adds an
  API surface for a build-time value (rejected).

## D4 — Ignore rules: exclude secrets, commit templates

**Decision**: root `.gitignore` changes from the blanket `.env.*` to:

```gitignore
.env
.env.*
!.env.example
!.env.testing
```

**Rationale**: today `.env.*` ignores `.env.example` too (the existing
`backend/.env.example` only survives because it predates/was force-added);
FR-005 requires committed templates, and the spec commits `.env.testing`.
Negation patterns are standard gitignore semantics. Personal `.env` files
stay excluded.

**Alternative considered**: per-tier `.gitignore` files (backend/, frontend/)
instead of root: the project already uses a single root `.gitignore`; follow
it (Constitution I).

## D5 — Removing the hardcoded AI credential (FR-004)

**Decision**: change `openai_api_key: str = "sk-proj-…"` in
`backend/app/core/config.py:32` to `openai_api_key: str = ""` (the documented
"disabled" sentinel), and delete the secret from history-visible source.
The credential must also be **revoked at the provider** — an operational
follow-up outside this repo, tracked in the spec.

**Rationale**: empty-key behavior is already fully specified and tested by
feature 004 (degrades to `ai_fallback` with reason "disabled" — FR-011);
the default becomes the safe placeholder instead of a live secret
(Constitution boundary rule: secrets MUST NOT be committed).

**Test-first note (Constitution III)**: a regression test must assert the
source default is empty/no credential-shaped string in
`app/core/config.py`, plus existing 004 fallback tests prove the disabled
path. Unit tests for Settings behavior (precedence, malformed type
fail-fast, `.env.testing` loading) go in `tests/unit/test_config.py`.

## D6 — Backend `.env` creation

**Decision**: create `backend/.env` locally with exactly today's effective
values (the current in-code defaults), so startup behavior is bit-identical
after the change (SC-001 / FR-013). It is git-ignored and acts as the
developer's starting point, distinct from `.env.example` (placeholders) and
`.env.testing` (rig values).

**Rationale**: the user's request is literal ("introduce .env file … with
correct values from config"); seeding it with the current defaults proves
the file is actually read (change a value → behavior changes) without any
behavioral delta on day one.
