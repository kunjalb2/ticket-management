---
description: "Task list for Environment File Configuration (feature 010)"
---

# Tasks: Environment File Configuration

**Input**: Design documents from `/specs/010-env-file-configuration/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/ (all present)

**Tests**: INCLUDED — Constitution III (Test-First) is non-negotiable in this
project; every behavior task below has a failing-test task written first.

**Organization**: Grouped by user story (US1–US4 from spec.md). All tasks use
the backend venv command style from CLAUDE.md
(`backend/.venv/Scripts/python …` — Windows-style layout, even on macOS).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1–US4)
- Exact file paths in every description

## Path Conventions

Web app — `backend/app/…`, `backend/tests/…`, `frontend/src/…` per plan.md
Project Structure.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Baseline verification — no project init needed (repo exists; no
new dependencies).

- [X] T001 Run the full existing backend suite (`cd backend && .venv/Scripts/python -m pytest`) and frontend checks (`cd frontend && npm run test && npx tsc --noEmit`) to capture a green baseline before any change; record any pre-existing failures
- [X] T002 [P] Verify `python-dotenv` is importable in the backend venv (`backend/.venv/Scripts/python -c "import dotenv; print(dotenv.__version__)"`) — research D1 depends on it being preinstalled via pydantic-settings; if missing, STOP and report (no new dependency is approved by plan.md)

**Checkpoint**: Baseline green, dependency present.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Ignore-rule fix required before ANY committed env file task
(US3, US4) can land; without it `.env.testing` / `.env.example` are ignored
by the blanket `.env.*` rule (research D4).

- [X] T003 Update `.gitignore` env section: replace blanket `.env` / `.env.*` with `.env`, `.env.*`, `!.env.example`, `!.env.testing` (negations per research D4); verify with `git check-ignore` that `backend/.env` and `frontend/.env` are ignored while `backend/.env.example`, `backend/.env.testing` (once created), `frontend/.env.example` are not

**Checkpoint**: Committed-file tasks unblocked; personal files still ignored.

---

## Phase 3: User Story 1 — Configure a tier by editing only an environment file (Priority: P1) 🎯 MVP

**Goal**: Both tiers read environment-specific values from `.env` files;
zero source edits to reconfigure.

**Independent Test**: Change one value in `backend/.env` (e.g.
`SESSION_TTL_DAYS`) and one in `frontend/.env` (e.g.
`VITE_API_PROXY_TARGET`), restart each tier, observe new value in effect;
`git status` shows no source modified.

### Tests for User Story 1 (write FIRST, verify they FAIL)

- [X] T004 [P] [US1] Create `backend/tests/unit/test_config.py` with failing tests: (a) precedence — constructing `Settings` with a real env var set yields the env var value even when a `.env` file holds a different value (FR-008); (b) missing file — `Settings(_env_file="/nonexistent/.env")` succeeds with in-code defaults (FR-009); (c) partial file — `.env` containing only `SESSION_TTL_DAYS=3` leaves every other field at its default (FR-009); (d) malformed fail-fast — `SESSION_TTL_DAYS=seven` in a temp `.env` raises a pydantic validation error whose message names the field (FR-010). Use `tmp_path` files; restore/never mutate the real `backend/.env` inside tests
- [X] T005 [P] [US1] Create `frontend/src/api/client.test.ts` with failing tests: (a) default base URL is `""` (same-origin) when `import.meta.env.VITE_API_BASE_URL` is undefined — stub via `vi.stubEnv`; (b) base URL equals the env value when set; (c) TypeScript surface: `VITE_API_BASE_URL`/`VITE_API_PROXY_TARGET` are `string | undefined` on `ImportMetaEnv` (compile-time, validated by `npx tsc --noEmit` in T015)

### Implementation for User Story 1

- [X] T006 [US1] Create `backend/.env` (git-ignored) with exactly today's effective defaults from `backend/app/core/config.py` — all 10 keys from the data-model.md registry (`DATABASE_URL`, `TEST_DATABASE_URL`, `SESSION_TTL_DAYS=7`, `LOCKOUT_THRESHOLD=5`, `LOCKOUT_WINDOW_MINUTES=15`, `COOKIE_SECURE=false`, `SKILL_TAG_MAX=20`, `OPENAI_API_KEY=` (empty for now; US2 makes the code default match), `OPENAI_MODEL=gpt-4.1-mini`, `OPENAI_TIMEOUT_SECONDS=10`) with brief comments (research D6; FR-013: zero behavioral delta)
- [X] T007 [US1] Add typed env declarations to `frontend/src/vite-env.d.ts`: `interface ImportMetaEnv { readonly VITE_API_BASE_URL?: string; readonly VITE_API_PROXY_TARGET?: string }` plus the standard `ImportMetaEnv`/`ImportMeta` augmentation (Constitution II — no `any`, no casts; contract: contracts/frontend-env.md)
- [X] T008 [US1] Update `frontend/vite.config.ts` to read `VITE_API_PROXY_TARGET` via `loadEnv(mode, process.cwd(), "")` and use it (default `http://localhost:8000`) as the `/api` proxy target, preserving current behavior when unset (research D3)
- [X] T009 [US1] Update `frontend/src/api/client.ts`: extract `getApiBaseUrl()` returning `import.meta.env.VITE_API_BASE_URL ?? ""` and pass it as `baseUrl` to `createClient<paths>({ credentials: "include", baseUrl: getApiBaseUrl() })` — default `""` reproduces today's same-origin behavior exactly (research D3)
- [X] T010 [US1] Create `frontend/.env` (git-ignored) with commented placeholder entries matching `frontend/.env.example` keys: `VITE_API_BASE_URL=` (empty = same-origin) and `VITE_API_PROXY_TARGET=http://localhost:8000`
- [X] T011 [US1] Run T004 + T005 tests to green (`backend/.venv/Scripts/python -m pytest tests/unit/test_config.py`; `cd frontend && npm run test`), then hand-verify per quickstart.md steps 1–2 and 6: restart backend with `SESSION_TTL_DAYS=1` → cookie `max_age` 1 day; restart frontend with proxy target :9999 → requests hit :9999; revert both

**Checkpoint**: US1 complete — reconfiguration is file-only in both tiers.

---

## Phase 4: User Story 2 — Secrets live only in environment files, never in source (Priority: P1)

**Goal**: No real credential anywhere in source control; AI credential
supplied only via `backend/.env`.

**Independent Test**: `grep -rn "sk-" backend/app frontend/src` finds no
credential; AI flow works with key from `.env` and degrades identically
with an empty key.

### Tests for User Story 2 (write FIRST, verify they FAIL)

- [X] T012 [P] [US2] Add failing regression tests to `backend/tests/unit/test_config.py`: (a) source-scan test reading `backend/app/core/config.py` from disk and asserting no substring matching `sk-` + 20+ word chars exists (FR-004 — fails today because line 32 carries the live key); (b) default-empty test asserting a bare `Settings()` with no env/file sources has `openai_api_key == ""` (the defined disabled sentinel, FR-011); (c) template-placeholder test asserting `backend/.env.example` and `frontend/.env.example` contain no `sk-`-shaped value (FR-005; `.env.example` files created in US4 — write the test now against paths, skip-not-pass: mark `pytest.skip` with reason "template not yet created" if a file is absent, and remove the skip in T022)

### Implementation for User Story 2

- [X] T013 [US2] In `backend/app/core/config.py`: replace `openai_api_key: str = "sk-proj-…"` with `openai_api_key: str = ""` and update the adjacent comment to state the empty-string-disabled contract and that the key comes from `.env` only (research D5; preserves feature-004 disabled behavior — FR-011)
- [X] T014 [US2] Run existing feature-004 fallback tests (`cd backend && .venv/Scripts/python -m pytest tests/unit -k ai` plus integration AI tests) proving the empty-key path yields `ai_fallback` reason "disabled" unchanged; then run T012 tests to green
- [X] T015 [US2] Hand-verify per quickstart.md steps 3–4: source-wide credential grep clean; with real key in `backend/.env` AI assignment works, with empty key tickets record `ai_fallback`/disabled; note in task completion that the exposed key MUST be revoked at the provider (operational follow-up, out of repo scope)

**Checkpoint**: US1 + US2 complete — MVP (both P1 stories) delivered.

---

## Phase 5: User Story 3 — Tests run from a dedicated test environment file (Priority: P2)

**Goal**: Full suite passes reproducibly from `backend/.env.testing` alone;
personal `.env` cannot leak into test runs.

**Independent Test**: Temporarily move `backend/.env` away, run
`pytest`, all green against `ticket_management_test`; restore.

### Tests for User Story 3 (write FIRST, verify they FAIL)

- [X] T016 [P] [US3] Add failing tests to `backend/tests/unit/test_config.py`: (a) `backend/.env.testing` parses and yields `test_database_url` ending in `ticket_management_test` and `openai_api_key == ""` (FR-006/FR-007 — fails: file does not exist yet); (b) file-content guard: `backend/.env.testing` contains NO `DATABASE_URL=` line (research D2 — the suite must never target the dev DB via this file); (c) override semantics: `load_dotenv(path, override=False)` does not clobber a pre-set real env var (pin the FR-008 interaction with research D1)

### Implementation for User Story 3

- [X] T017 [US3] Create `backend/.env.testing` (committed) with exactly the two lines from contracts/test-env.md: `TEST_DATABASE_URL=mysql+asyncmy://root:@localhost:3306/ticket_management_test` and `OPENAI_API_KEY=`, plus comments stating no-secrets and no-`DATABASE_URL` rules (research D2)
- [X] T018 [US3] Update `backend/tests/conftest.py`: before `from app.core.config import get_settings`, add `from dotenv import load_dotenv` and `load_dotenv(Path(__file__).resolve().parents[1] / ".env.testing", override=False)` at module import (research D1 — env vars set without overriding, so real env vars and, in Settings, they beat any personal `.env` file values); keep `settings = get_settings()` / `TEST_DB_URL` as-is
- [X] T019 [US3] Run full suite twice per quickstart.md step 5: (a) with `backend/.env` temporarily moved away — all green, targeting `ticket_management_test`; (b) with a personal `backend/.env` pointing `DATABASE_URL` at a scratch database — suite still targets `ticket_management_test` (story-3 scenario 3); run T016 tests to green

**Checkpoint**: US3 complete — test configuration is one reviewable file.

---

## Phase 6: User Story 4 — New contributor self-serve from committed templates (Priority: P3)

**Goal**: Committed `.env.example` templates document every supported
setting; copying them yields a working system (SC-004, SC-005).

**Independent Test**: Fresh clone → copy templates → fill by comments →
both tiers start; template keys exactly match the setting registry.

### Tests for User Story 4 (write FIRST, verify they FAIL)

- [X] T020 [P] [US4] Add failing key-parity tests to `backend/tests/unit/test_config.py`: parse `backend/.env.example` and assert its key set equals exactly the 10 `Settings` model fields (derive expected keys from `Settings.model_fields`, upper-cased — SC-005 no drift either direction; fails: current example omits 4 settings)
- [X] T021 [P] [US4] Add failing key-parity test to `frontend/src/api/client.test.ts`: read `frontend/.env.example` and assert its key set equals exactly `{VITE_API_BASE_URL, VITE_API_PROXY_TARGET}` (fails: file does not exist)

### Implementation for User Story 4

- [X] T022 [US4] Rewrite `backend/.env.example` listing all 10 registry keys (data-model.md) with placeholder values (e.g. `OPENAI_API_KEY=` empty with the "empty disables AI" comment, `DATABASE_URL=mysql+asyncmy://root:@localhost:3306/ticket_management`) and a per-key comment explaining meaning/units; copy-to-`.env` instructions in the header (FR-005); remove the T012c template-absent skips and confirm those assertions now run
- [X] T023 [P] [US4] Create `frontend/.env.example` with both keys, placeholder values, and comments (same-origin default; dev-proxy-only note for `VITE_API_PROXY_TARGET` per contracts/frontend-env.md)
- [X] T024 [US4] Run T020 + T021 to green; hand-verify quickstart.md step 7 by simulating fresh-clone setup (copy examples → `.env`, start both tiers)

**Checkpoint**: All four stories independently functional.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T025 [P] Update `CLAUDE.md` Commands section: add a short "Environment files" note — `backend/.env` (personal), `backend/.env.testing` (test rig), `frontend/.env`, `.env.example` templates as the place to change environment-specific values; state precedence (env var > `.env` > default)
- [X] T026 Run all quality gates end-to-end: `cd backend && .venv/Scripts/python -m pytest && .venv/Scripts/python -m mypy app`; `cd frontend && npm run test && npx tsc --noEmit && npm run build` — all clean (gates 1–2); confirm no Alembic migration needed (gate 3 n/a), no OpenAPI change (gate 4 n/a — do NOT run `npm run generate-api`)
- [X] T027 Run the full `specs/010-env-file-configuration/quickstart.md` validation (steps 0–7) and confirm `git status` hygiene: `backend/.env` + `frontend/.env` untracked-ignored; `.env.example` ×2, `.env.testing`, `config.py`, `conftest.py`, `vite.config.ts`, `client.ts`, `vite-env.d.ts`, `.gitignore`, `CLAUDE.md` modified/added as expected

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: none — start immediately
- **Foundational (Phase 2, T003)**: depends on T002; **blocks** T017 (US3) and T022/T023 (US4) — any task creating a committed env file
- **US1 (Phase 3)**: depends on Phase 1 only (backend/.env and frontend/.env are git-ignored files; T003 not required for them, but T003 may proceed in parallel)
- **US2 (Phase 4)**: depends on T006 (backend/.env exists so the key has a home); independent of US3/US4
- **US3 (Phase 5)**: depends on T003 (committed file) and US2 (T013) so `OPENAI_API_KEY=` empty in `.env.testing` matches the now-empty code default; depends on T006 so the "personal file cannot leak" test has a personal file to hide
- **US4 (Phase 6)**: depends on T003 (templates committed) and T007 (typed keys exist to enumerate for frontend parity)
- **Polish (Phase 7)**: depends on all stories

### User Story Dependencies

- US1 → US2 (T013's key lands in the file T006 created)
- US2 → US3 (empty-key default must exist before `.env.testing` pins it)
- US3, US4 both depend on T003; otherwise independent of each other

### Within Each Story

Tests (T004/T005/T012/T016/T020/T021) MUST be written and FAIL before their
implementation tasks. No story modifies another story's files except where
the dependency graph above states it.

### Parallel Opportunities

- T001‖T002 (Phase 1)
- T004‖T005, T012, T016, T020‖T021 (test-first tasks, different files)
- T007‖T008 (frontend typing vs vite config — different files) before T009
- T022‖T023 (two template files)
- T025 (docs) parallel with T026

---

## Parallel Example: User Story 1

```bash
# Failing tests first, together:
Task: "test_config.py precedence/missing/partial/malformed tests (T004)"
Task: "client.test.ts base-url tests (T005)"

# Then frontend file tasks, together:
Task: "vite-env.d.ts typed env (T007)"
Task: "vite.config.ts loadEnv proxy target (T008)"
```

---

## Implementation Strategy

### MVP First (US1 + US2 only — both are P1)

1. Phase 1 setup → Phase 2 T003
2. Phase 3 (US1) → validate via quickstart steps 1–2, 6
3. Phase 4 (US2) → validate via quickstart steps 3–4
4. **STOP and VALIDATE**: credential gone from source, both tiers
   file-configurable. Ship-ready state.

### Incremental Delivery

- +US3 → test rig reproducibility from one committed file
- +US4 → contributor templates; drift-proofed by parity tests
- Polish → docs, all gates, full quickstart

## Notes

- Constitution III: every implementation task above is preceded by failing
  tests; do not implement before observing the right failure.
- Do not commit `backend/.env` or `frontend/.env` — T003's ignore rules
  protect this; verify with `git status` in T027.
- The exposed OpenAI key must be revoked at the provider (T015 note) — repo
  removal alone is insufficient.
