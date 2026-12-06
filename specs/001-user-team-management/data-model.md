# Data Model: User & Team Management

**Feature**: `001-user-team-management` | **Date**: 2026-10-30

Entities below map to SQLAlchemy 2.0 typed models in `backend/app/models/`.
Validation rules are enforced in Pydantic v2 schemas at the API edge;
constraints are enforced in MySQL so nothing can bypass the service layer.

## Entity Relationship Overview

```text
Team 1 ──── n User            (members; each non-admin User belongs to exactly one Team)
Team n ──── n User            (leaders; junction table team_leaders — a team has 0..n leaders,
                               a leader may lead 0..n teams; independent of membership)
User 1 ──── 0..1 SkillProfile (only while the user's team is the Support team)
User 1 ──── n Session         (active login sessions)
User 1 ──── n LoginAttempt    (failed sign-in attempts, for rate limiting)
```

## Entities

### User

A person with an account. Table: `users`.

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| id | BIGINT PK | auto | |
| full_name | VARCHAR(120) | not null | |
| email | VARCHAR(255) | not null, **unique** | FR-007; login identifier |
| password_hash | VARCHAR(255) | not null | argon2id (research D2); never serialized |
| role | ENUM('super_admin','team_leader','team_member') | not null | single role per user (spec assumption) |
| team_id | BIGINT FK → teams.id | null | required for leader/member; MUST be null for super_admin (FR-009) |
| is_active | BOOLEAN | not null, default true | deactivation (FR-011) |
| created_at / updated_at | DATETIME | not null | UTC timestamps |

Validation rules (Pydantic edge):
- email: valid email format, lowercase-normalized, unique (error: "already in use")
- full_name: 1–120 chars, non-blank
- role/team consistency: super_admin ⇔ team_id null; leader/member ⇒ team_id
  present and team active for new assignments (FR-003)

### Team

An organizational unit. Table: `teams`.

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| id | BIGINT PK | auto | |
| name | VARCHAR(80) | not null, **unique** | FR-001; case-insensitive uniqueness |
| description | VARCHAR(500) | null | optional |
| is_active | BOOLEAN | not null, default true | deactivation (FR-003) |
| created_at / updated_at | DATETIME | not null | |

Rules:
- Leadership lives in the `team_leaders` junction table (below), never on
  the team row.
- Deactivation does not alter memberships (spec assumption); it only blocks
  new assignments.

### TeamLeader

A leadership assignment: a User (with the Team Leader role) leads a Team.
Table: `team_leaders` — many-to-many, independent of membership (FR-004,
FR-005; clarified 2026-10-30).

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| team_id | BIGINT FK → teams.id | PK part, not null | |
| user_id | BIGINT FK → users.id | PK part, not null | composite PK (team_id, user_id) prevents duplicate assignment (research D9) |
| created_at | DATETIME | not null | |

Rules:
- user_id MUST reference an active user whose role is `team_leader`
  (eligibility clarified 2026-10-30); service enforces this on write.
- No uniqueness on user_id — one person may lead many teams.
- No minimum/maximum rows per team (0..n leaders, clarified 2026-10-30).
- Deleting a row removes the leadership; nothing else changes.

### SkillProfile

Support Team member's professional profile. Table: `skill_profiles`.

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| id | BIGINT PK | auto | |
| user_id | BIGINT FK → users.id | not null, **unique** | one profile per person (FR-017) |
| skills | JSON | not null | array of non-empty tags, ≥1 required (spec US4), max 20 |
| years_experience | SMALLINT | not null, 0–50 | |
| bio | TEXT | not null | free-text, max 5000 chars |
| created_at / updated_at | DATETIME | not null | |

Rules:
- Read/write permitted only while the owner's team is the Support team
  (FR-016). Profile rows are retained when the owner moves teams (spec edge
  case: frozen, not deleted).

### Session

Server-side login session (research D1). Table: `sessions`.

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| id | BIGINT PK | auto | |
| user_id | BIGINT FK → users.id | not null | cascade delete on user delete (not used normally; deactivation, not deletion) |
| token_hash | VARCHAR(64) | not null, **unique** | SHA-256 of the opaque cookie token |
| expires_at | DATETIME | not null | sliding window (7 days default, config) |
| created_at | DATETIME | not null | |

Rules: created on successful login; deleted on logout, password reset, and
user deactivation (FR-011, FR-020). Expired rows are rejected on lookup
(periodic cleanup may be added later — not needed for correctness).

### LoginAttempt

Failed sign-in record for rate limiting (research D4). Table: `login_attempts`.

| Field | Type | Constraints | not null | |
|-------|------|-------------|----------|---|
| id | BIGINT PK | auto | | |
| email | VARCHAR(255) | index | the attempted email (may not exist as a user) | |
| attempted_at | DATETIME | index | not null | UTC |

Rules: ≥5 failures for an email within 15 minutes ⇒ login for that email
locked 15 minutes (configurable). Successful login deletes the email's
pending attempts.

## State Transitions

### Team

```text
(creation) → active ⇄ inactive
active → inactive    : admin deactivates (leader & members unchanged; blocks new assignments)
inactive → active    : admin reactivates
leader assignment    : add/remove rows in team_leaders; a user may lead many
                       teams; 0..n leaders per team (clarified 2026-10-30)
```

### User

```text
(creation) → active ⇄ inactive
active → inactive    : admin deactivates ⇒ all Session rows deleted (FR-011)
inactive → active    : admin reactivates
role/team change     : admin edits; subject to FR-009/FR-010 guards
last super_admin     : cannot be deactivated or demoted (FR-010)
```

### SkillProfile

```text
absent → present     : Support member creates (PUT, create-or-update per FR-017)
present → present    : Support member updates
owner leaves Support : retained but inaccessible (frozen)
owner rejoins Support: accessible again, values intact
```

## MySQL DDL Summary (Alembic target)

- `teams`: unique(name)
- `users`: unique(email), FK team_id → teams.id
- `team_leaders`: composite PK (team_id, user_id); FK team_id → teams.id;
  FK user_id → users.id
- `skill_profiles`: unique(user_id), FK user_id → users.id
- `sessions`: unique(token_hash), FK user_id → users.id
- `login_attempts`: index(email), index(attempted_at)

Enums stored as MySQL ENUM per above; all timestamps UTC `DATETIME`.
Initial schema ships as migration `0001_initial` (single migration —
Constitution I: no premature split).
