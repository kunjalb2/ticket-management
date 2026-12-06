# Feature Specification: Environment File Configuration

**Feature Branch**: `010-env-file-configuration`

**Created**: 2026-12-06

**Status**: Draft

**Input**: User description: "We need to introduce .env file for frontend and backend. So, we don't end up with getting and reading the values from the config file for chang. Make and .env.testing file as well with correct values from config."

## User Scenarios & Testing *(mandatory)*

The "users" of this feature are developers and operators who install, run,
test, and deploy the Ticket Management System.

### User Story 1 - Configure a tier by editing only an environment file (Priority: P1)

A developer who wants to change how the application behaves in their
environment (database location, session lifetime, AI provider credentials,
the address the frontend uses to reach the API) opens the application's
environment file, edits the value, and restarts the application. They never
open or modify source code or in-code default configuration to make an
environment-specific change.

**Why this priority**: This is the core problem the feature exists to solve —
today, environment-specific values (including a live AI provider credential)
sit in source code, so every change means a code edit, a diff, and a risk of
committing machine-specific or secret values.

**Independent Test**: Can be fully tested by changing one value in each
tier's environment file, restarting that tier, and observing the new value
take effect — with zero source files modified.

**Acceptance Scenarios**:

1. **Given** a fresh checkout of the project, **When** a developer creates an
   environment file for the backend with their local database address and
   starts the backend, **Then** the backend connects using the address from
   the environment file without any source-code change.
2. **Given** a fresh checkout of the project, **When** a developer creates an
   environment file for the frontend specifying where the API lives and starts
   the frontend, **Then** the frontend talks to that API location without any
   source-code change.
3. **Given** the application is running with a value from the environment
   file, **When** the developer changes that value and restarts, **Then** the
   new value takes effect and the old value (previously baked into source
   defaults) is no longer consulted for that environment.

---

### User Story 2 - Secrets live only in environment files, never in source (Priority: P1)

An operator replaces the AI provider credential currently written directly in
the backend source with a value supplied through the environment file.
Source-controlled code contains no credentials, and environment files holding
real secrets are excluded from source control. Committed example templates
document every supported setting with safe, non-secret placeholder values.

**Why this priority**: A real, working provider credential is currently
committed in source. This is both a security exposure and a direct violation
of the project's boundary rule that secrets MUST NOT be committed — it must
be fixed with the same priority as the core mechanism.

**Independent Test**: Can be fully tested by searching all source-controlled
files for credential values (finding none), confirming secret-bearing
environment files are excluded from source control, and confirming the
application still functions when the credential is supplied only via the
environment file.

**Acceptance Scenarios**:

1. **Given** the current source tree, **When** any file that ships with the
   project is searched for the AI provider credential, **Then** no real
   credential is found; it exists only in a locally created, source-control-
   excluded environment file.
2. **Given** a developer supplies the AI credential only through the backend
   environment file, **When** AI assignment runs for a ticket, **Then** the
   credential from the environment file is used and AI assignment behaves
   exactly as before.
3. **Given** a developer supplies no AI credential (empty in the environment
   file), **When** AI assignment runs, **Then** the system degrades exactly as
   the current "disabled" behavior (records a fallback outcome, tickets
   behave as without AI) — no crash, no partial configuration.

---

### User Story 3 - Tests run from a dedicated test environment file (Priority: P2)

A developer or CI pipeline runs the test suite using a dedicated test
environment file whose values mirror the project's established test
configuration (its own throwaway database, no real provider credentials).
Test runs do not depend on a developer's personal environment file, on
interactive shell variables, or on values buried in test setup code —
behavior-affecting settings for tests come from one reviewable place.

**Why this priority**: Valuable for repeatability and CI, but the system
works today via in-code test defaults; it unblocks rather than enables.

**Independent Test**: Can be fully tested by running the test suite with only
the test environment file present (no developer environment file) and
observing all tests pass against the expected throwaway database.

**Acceptance Scenarios**:

1. **Given** the test environment file with values matching the current test
   configuration (separate test database, empty/disabled AI credential), and
   **no** personal environment file present, **When** the full test suite
   runs, **Then** every test passes against the configured test database.
2. **Given** the test environment file exists, **When** a reviewer reads it,
   **Then** every value visibly corresponds to a setting the test rig relies
   on, with nothing machine-specific or secret.
3. **Given** a developer's personal environment file points at their own
   database, **When** the test suite runs using the test environment file,
   **Then** the tests still target the test database — the personal file does
   not leak into test runs.

---

### User Story 4 - New contributor can self-serve setup from committed templates (Priority: P3)

A new contributor clones the project, finds a committed example environment
file for each tier listing every supported setting with a comment explaining
it and a safe default, copies them, fills in local values, and has a working
system — without reading source code to discover which settings exist.

**Why this priority**: Pure onboarding convenience; it depends on stories 1
and 2 and adds no new behavior.

**Independent Test**: Can be fully tested by having a fresh environment
follow only the committed templates and setup instructions, then confirming
the application starts and basic flows work.

**Acceptance Scenarios**:

1. **Given** only the committed example templates (no real environment
   files), **When** a new contributor copies each template, fills in values
   indicated by its comments, and starts each tier, **Then** each tier starts
   successfully.
2. **Given** the committed templates, **When** they are compared against the
   settings the applications actually read, **Then** every supported setting
   is present in the template (nothing configurable is undocumented) and no
   template entry is dead (nothing listed that is ignored).

### Edge Cases

- What happens when the environment file is missing entirely? The
  application MUST still start using the same safe defaults it uses today
  (existing behavior preserved); a missing file is not an error.
- What happens when the environment file exists but omits some settings?
  Omitted settings fall back to the same safe defaults; a partial file is
  valid.
- What happens when a value in the environment file is malformed (e.g., text
  where a number is expected)? The application MUST fail fast at startup with
  an error that names the offending setting — never silently fall back or
  misbehave at runtime.
- What happens when a real secret is accidentally placed in a committed
  template? Templates MUST contain only placeholders; the credential
  currently committed in backend source MUST be removed and treated as
  compromised (revoked by the owner — out of system scope, flagged here).
- How does the system handle two sources for the same setting (a shell
  variable and the environment file)? A real environment variable MUST win
  over the file value, matching conventional precedence, so temporary
  overrides remain possible without editing files.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The backend MUST read all of its changeable settings from an
  environment file (`backend/.env`) at startup, so no environment-specific
  value needs to be changed in source code.
- **FR-002**: The frontend MUST support an environment file
  (`frontend/.env`) supplying its environment-specific values (at minimum,
  where the backend API is reached), so no environment-specific value needs
  to be changed in source code.
- **FR-003**: Every setting currently available as an in-code default in the
  backend configuration MUST remain settable through the environment file
  with identical meaning and units; no setting is lost or renamed in a way
  that breaks existing documented configuration.
- **FR-004**: The backend source MUST NOT contain any real credential; the
  currently committed AI provider credential MUST be removed from source and
  supplied only via the environment file.
- **FR-005**: Environment files holding real local values (`backend/.env`,
  `frontend/.env`) MUST be excluded from source control via ignore rules;
  committed example templates (`backend/.env.example`,
  `frontend/.env.example`) MUST list every supported setting with safe
  placeholder values and explanatory comments.
- **FR-006**: A dedicated test environment file (`backend/.env.testing`) MUST
  exist with values that reproduce the project's current test configuration
  (separate throwaway test database, AI credential disabled/empty), so the
  test suite runs reproducibly without a personal environment file.
- **FR-007**: The test suite MUST load its configuration from
  `.env.testing` when run, and the test database it targets MUST be the one
  declared in that file.
- **FR-008**: A real environment variable MUST take precedence over the same
  setting in the environment file (temporary overrides without file edits).
- **FR-009**: A missing or partial environment file MUST NOT prevent startup;
  safe defaults (the same ones in effect today) apply to unspecified
  settings.
- **FR-010**: A malformed value in an environment file (wrong type for a
  declared setting) MUST cause a fail-fast startup error identifying the
  setting, not a silent default or runtime failure.
- **FR-011**: With an empty AI credential supplied via the environment file,
  AI assignment MUST behave exactly as the current disabled behavior
  (fallback outcome recorded, no crash) — the degradation path is preserved.
- **FR-012**: Frontend environment values MUST be fixed at build/start time
  of the frontend and MUST NOT be supplied from the backend's environment
  file or the API contract; the two tiers' files are independent.
- **FR-013**: All existing behavior driven by these settings (session
  lifetime, lockout policy, cookie security, AI model/timeout, database
  connections) MUST be unchanged when the corresponding environment values
  are set to today's defaults — this feature changes where values come from,
  not what they do.

### Key Entities *(include if feature involves data)*

- **Environment file (per tier)**: A local, source-control-excluded file of
  setting name/value pairs for one application tier (backend or frontend).
  Not shown to end users; consumed at startup/build time only.
- **Test environment file**: A committed-safe file of setting name/value
  pairs used by the automated test suite, mirroring the established test
  configuration (test database, disabled AI credential); contains no secrets.
- **Example template (per tier)**: A source-controlled file documenting every
  supported setting with safe placeholders and comments; never contains real
  credentials.
- **Setting**: A single named, typed configuration value (e.g., database
  address, session lifetime, credential, API location) with a defined safe
  default and defined precedence (real environment variable over file value
  over default).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A developer can reconfigure any environment-specific setting
  for either tier by editing exactly one file, with zero source-code changes
  — verified end-to-end for database location (backend) and API location
  (frontend).
- **SC-002**: A scan of all source-controlled project files finds zero real
  credentials after this feature ships (the currently committed AI provider
  key is gone from source).
- **SC-003**: The full test suite passes with only the test environment file
  present and no personal environment file, reproducibly across runs.
- **SC-004**: A new contributor reaches a running system using only the
  committed templates and existing setup documentation, in under 15 minutes,
  without consulting source code for configuration discovery.
- **SC-005**: 100% of settings documented in the committed templates are
  actually read by the corresponding tier, and 100% of settings the tier
  reads appear in the template (no drift in either direction).

## Assumptions

- The backend settings mechanism (typed, environment-driven settings with
  optional `.env` support) already exists and simply needs an actual `.env`
  in place, `.env.testing`, and the hardcoded credential removed; no new
  settings surface is designed.
- The frontend currently has exactly one environment-specific value that
  matters — where the backend API is reached (today hardcoded in the dev
  server proxy target). The frontend environment file covers that value and
  any similar build-time values; runtime per-user configuration is out of
  scope.
- `.env.testing` contains no secrets (empty/disabled AI credential, local
  test database) and is therefore safe to keep in source control; personal
  `.env` files are not committed.
- The AI provider credential currently committed in source is treated as
  compromised; revoking/rotating it at the provider is an operational action
  outside this system's scope but is called out for the owner.
- Precedence follows the ecosystem convention: real environment variable >
  environment file > in-code safe default.
- Deployments (production hosting) are out of scope; this feature concerns
  local development, testing, and configuration hygiene.
