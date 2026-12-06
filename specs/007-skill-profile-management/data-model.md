# Data Model: Skill Profile Management

**Feature**: `007-skill-profile-management` | **Date**: 2026-11-01  

Entities below map to SQLAlchemy 2.0 typed models in `backend/app/models/`. Validation rules are enforced in Pydantic v2 schemas at the API edge; constraints and indexes are enforced in MySQL.

## Entity Relationship Overview

```text
User 1 ──── 0..1 SkillProfile  (1:1 profile per user; available to any user)
User 1 ──── n UserHistory      (append-only audit trail: subject user)
User 1 ──── n UserHistory      (append-only audit trail: actor user)
```

---

## Entities

### SkillProfile

Stores user competence tags, optional proficiency ratings, and personal bio.  
Table: `skill_profiles`.

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| `id` | BIGINT PK | auto-increment | Primary key |
| `user_id` | BIGINT FK → `users.id` | not null, **unique** (`uq_skill_profiles_user`) | One profile per user |
| `skills` | JSON | not null | Array of `SkillItem` objects |
| `years_experience` | SMALLINT | not null, default 0 | Overall experience in years |
| `bio` | TEXT(5000) | not null, default "" | Free-text bio |
| `created_at` | DATETIME | not null, server_default now() | Timestamp |
| `updated_at` | DATETIME | not null, server_default now(), onupdate now() | Timestamp |

#### SkillItem Schema (JSON element in `skills`)

```json
{
  "name": "Python",
  "proficiency": "Expert"
}
```

- `name`: string (1..50 characters, stripped, non-empty).
- `proficiency`: optional string enum (`Beginner`, `Intermediate`, `Expert`, or `null`).

#### Validation Rules (Pydantic edge)
- `skills`: list of `SkillItem` objects, length `0..50`. Empty list is valid.
- Duplicate detection: Tags are compared case-insensitively (`s.name.strip().lower()`). Duplicates are rejected with error: `"Duplicate skill tag: '<tag>' is already added"`.
- Backward compatibility: If an item in stored JSON is a plain string (legacy data), the schema deserializes it as `{"name": str, "proficiency": null}`.
- `bio`: string, maximum 5,000 characters. Empty string is valid.
- `years_experience`: integer, `0 <= years_experience <= 50`. Default 0.

---

### UserHistory (Audit Trail)

Append-only immutable record of changes made to user accounts and skill profiles.  
Table: `user_history`.

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| `id` | BIGINT PK | auto-increment | Primary key |
| `user_id` | BIGINT FK → `users.id` | not null, indexed (`ix_user_history_user_id`) | Subject user whose profile changed |
| `actor_id` | BIGINT FK → `users.id` | not null, indexed (`ix_user_history_actor_id`) | User who performed the action |
| `event_type` | VARCHAR(50) | not null | e.g., `skill_profile_updated` |
| `detail` | JSON | not null | Delta details of the change |
| `created_at` | DATETIME | not null, server_default now(), indexed | Audit timestamp (immutable) |

#### Event Detail Schema (`detail` JSON)

```json
{
  "skills_added": ["Docker (Intermediate)"],
  "skills_removed": ["PHP"],
  "skills_updated": ["Python: Beginner -> Expert"],
  "bio_changed": true
}
```

---

### User (Existing Model Extension)

Table: `users`.

The `User` model gains an optional direct relationship to `SkillProfile` and `UserHistory`:
- `skill_profile: Mapped[SkillProfile | None] = relationship("SkillProfile", uselist=False, lazy="selectin")`
- `history: Mapped[list[UserHistory]] = relationship("UserHistory", foreign_keys="UserHistory.user_id", lazy="selectin", order_by="desc(UserHistory.created_at)")`

The public serialization schema `UserPublic` is updated to expose a compact skill tag preview:
- `skills: list[str] = Field(default_factory=list)` (returns tag names for fast UI rendering in table listings).

---

## State & Transition Invariants

1. **Profile Initialization**: A user starts with no `SkillProfile` row. When they or an authorized manager first save skills/bio, the row is inserted with `user_id`.
2. **Profile Clearance**: Clearing all skills and bio updates the existing row with `skills = []` and `bio = ""` rather than deleting the row, preserving `created_at` and profile identity.
3. **Audit Immutability**: `user_history` rows have no `updated_at` column. Once created, history rows are never modified or deleted.
4. **Team/Role Reassignment Invariant**: Updating a user's role or team does not modify or delete their `SkillProfile`. Management authorization dynamically recalculates based on the user's current team leadership.
