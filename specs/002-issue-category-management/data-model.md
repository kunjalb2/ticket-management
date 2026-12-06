# Data Model: Issue Category Management

**Feature**: `002-issue-category-management` | **Date**: 2026-10-30

Entities below map to the SQLAlchemy 2.0 typed model in
`backend/app/models/category.py`. Validation rules are enforced in Pydantic v2
schemas at the API edge; constraints are enforced in MySQL so nothing can
bypass the service layer — same discipline as 001's data-model.md.

## Entity Relationship Overview

```text
Category  ──── (future) Ticket     (tickets reference categories by FK; decided in
                                    the future ticket spec — no ticket table exists yet.
                                    Deactivation never removes the category row, so the
                                    FK survives indefinitely — FR-008)
```

This feature adds exactly one table. No junction tables, no new relationships
to existing entities.

## Entities

### Category

A classification a ticket can belong to. Table: `categories`.

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| id | BIGINT PK | auto | Stable historical reference (FR-008) |
| name | VARCHAR(80) | not null, **unique** | FR-004; trimmed at the schema edge, case-insensitive via MySQL `utf8mb4_0900_ai_ci` collation (research D2); uniqueness spans active AND deactivated rows (FR-010) |
| description | VARCHAR(500) | null | Optional |
| needs_approval | BOOLEAN | not null, default false | FR-005/FR-006/FR-007; the ticket workflow's routing flag (research D6) |
| is_active | BOOLEAN | not null, default true | Soft deactivation — never deleted (FR-008; research D1) |
| created_at / updated_at | DATETIME | not null | `TimestampMixin`, same as `teams` |

Validation rules (Pydantic edge):

- name: required, 1–80 chars after trimming; leading/trailing whitespace
  stripped before validation so `" Bug "` ≡ `"Bug"` (FR-004, research D2)
- description: optional, ≤500 chars
- needs_approval: explicit boolean; defaults to `false` on create when
  omitted (FR-005); on update, absent field ≠ false field (`bool | None`,
  FR-007, research D3)

State transitions:

```text
            create                      deactivate                    reactivate
  (new row) ───────▶ ACTIVE ────────────────▶ INACTIVE ────────────────▶ ACTIVE
   is_active=true     │  (flag/name/description freely editable in both states)
                      └──────────▶ edit stays ACTIVE
```

- Deactivate is idempotent (already-inactive → 200, no change; research D7).
- Reactivate is idempotent (already-active → 200, no change).
- Rename within either state is subject to the same uniqueness rule (FR-004);
  a deactivated category's own name blocks any other category from taking it
  (FR-010).

## Migration

Alembic revision `0002_create_categories` (single `down_revision` → `0001_initial`):

- **upgrade**: create `categories` with the columns/constraints above.
- **downgrade**: drop `categories`. Safe — no other table references it yet
  (the future ticket table will define its FK with its own migration; when
  that exists, dropping categories will require tickets to be handled first,
  which is that spec's concern).

## Out of scope here (decided by the future ticket spec)

- The `tickets` table and its FK to `categories.id`
- Whether a ticket snapshots the flag at creation (spec.md edge case
  explicitly defers in-flight-ticket behavior to the ticket spec)
- Category usage counts/statistics
