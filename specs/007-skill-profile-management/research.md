# Research & Architecture Decisions: Skill Profile Management

**Feature**: `007-skill-profile-management`  
**Date**: 2026-11-01  
**Status**: Completed  

---

## Decision 1: Skill Data Representation & Backward Compatibility (D1)

### Context
In feature 001, `SkillProfile` was defined with a JSON column `skills`, a `years_experience` column, and a `bio` column. In the initial implementation, `skills` stored a list of strings (`["PHP", "Java"]`), and `years_experience` was an integer. 
The new requirements mandate:
- Free-text skill tags (not a fixed enum, new tags added ad-hoc).
- Optional proficiency level per skill (e.g., Beginner, Intermediate, Expert).
- Optional free-text bio.
- Both empty skill list and empty bio are valid.
- Duplicate tags for the same user must be rejected (case-insensitive and trimmed).

### Decision
Represent each skill entry as a structured object:
```json
{
  "name": "Python",
  "proficiency": "Expert"
}
```
Where `proficiency` is an optional enum: `Beginner | Intermediate | Expert | null`.

To guarantee 100% backward compatibility:
- Pydantic schema `SkillItem`:
  - `name: str` (min length 1, max length 50, stripped).
  - `proficiency: Optional[Literal["Beginner", "Intermediate", "Expert"]] = None`.
- Pydantic validator supports polymorphic deserialization: if an incoming element from the database is a plain string `"Python"`, it automatically normalizes to `SkillItem(name="Python", proficiency=None)`.
- When serializing to persistence, `skills` is stored as an array of objects `[{"name": str, "proficiency": str | null}]`.
- In `SkillProfileIn`, `skills` allows `0..50` items (empty list is valid). Uniqueness is validated case-insensitively on `name.lower()`.
- `years_experience` remains on the database model but becomes optional in request schemas (defaulting to 0 if omitted) to prevent validation errors for profiles specifying per-skill proficiency rather than global years.

### Alternatives Considered
1. **Separate relational table `user_skills`**: Rejected per Principle I (Simplicity First). The JSON column already exists in MySQL/SQLAlchemy, and profiles have at most tens of skills per user. Adding relational tables, join queries, and multiple foreign keys increases schema complexity without performance or modeling benefits.
2. **Simple string concatenation (e.g., `"Python:Expert"`)**: Rejected. Parsing delimited strings is error-prone, fragile, and leaks formatting details to UI clients. Structured JSON objects provide clean typing.

---

## Decision 2: Permission Model & Scoping (D2)

### Context
The permission rules are explicitly defined:
1. Any authenticated user can view, add, edit, and delete their own skill profile and bio.
2. A Team Leader can view, add, edit, and delete skill profiles for members of their own team.
3. Super Admin can view, add, edit, and delete skill profiles for any user.
4. No other role may view or modify another user's skill profile.

### Decision
Implement centralized authorization checks in `skill_profile_service`:
- `can_manage_skills(actor: User, target_user: User, db: AsyncSession) -> bool`:
  - `actor.id == target_user.id` -> Allowed.
  - `actor.role == UserRole.super_admin` -> Allowed.
  - `actor.role == UserRole.team_leader`: Check if `target_user.team_id` is among the teams led by `actor` (querying the `team_leaders` table). If yes -> Allowed; otherwise -> Denied.
  - Any other scenario -> Denied (raises `403 Forbidden`).
- Remove the legacy `_ensure_support_member` restriction from 001. Skill profiles are now available to any user across the system.
- On the frontend:
  - Users can always navigate to `/profile` to manage their own skills.
  - In `/users`, Super Admins see all users and can edit any profile. Team Leaders can view user profiles and edit skills for their team members.
  - In `/roster`, Team Leaders see their team members and have a direct "Manage Skills" action.

### Alternatives Considered
1. **Hardcoding role checks in FastAPI route decorators**: Rejected. Scoping depends on dynamic relationship between `actor.id` and `target_user.team_id`, which requires database lookup. A dedicated service-level authorization function keeps route handlers clean and testable.

---

## Decision 3: Audit Trail Architecture (D3)

### Context
Requirement 5 states:
"Skill profile changes (added/removed skill, bio changed) are recorded in the user's activity history with actor (who made the change) and timestamp, consistent with the existing audit logging used elsewhere in the system."

### Decision
Introduce a dedicated append-only audit model `UserHistory` (database table `user_history`) mirroring the proven design of `TicketHistory`:
- Columns:
  - `id`: BigInteger primary key, autoincrement.
  - `user_id`: BigInteger, ForeignKey `users.id`, indexed.
  - `actor_id`: BigInteger, ForeignKey `users.id`, nullable=False.
  - `event_type`: String(50), nullable=False (e.g., `skill_profile_updated`).
  - `detail`: JSON, nullable=False, structured delta payload:
    ```json
    {
      "skills_added": ["Docker (Intermediate)"],
      "skills_removed": ["PHP"],
      "skills_updated": ["Python: Beginner -> Expert"],
      "bio_changed": true
    }
    ```
  - `created_at`: DateTime(timezone=True), default=func.now(), indexed.
- Expose endpoint `GET /api/users/{user_id}/history` accessible to the user, their Team Leader, and Super Admin.

### Alternatives Considered
1. **Reusing `TicketHistory`**: Rejected. `TicketHistory` has a foreign key to `tickets.id` and ticket-specific enums (`approved`, `rejected`, `ai_assigned`). Polluting ticket history with user profile events violates clean domain separation.
2. **Text log files**: Rejected. Unqueryable from the UI, violates the requirement for user activity history display.

---

## Decision 4: Downstream AI Assignment Integration (D4)

### Context
Requirement 4 states:
"Confirm that 004-ai-ticket-assignment's OpenAI matching call reads skill data from this same structure (no separate/stale skill source), so that any skill added or removed here is immediately reflected in future AI assignment recommendations."

### Decision
In `ai_assignment_service._gather_candidates(db)`:
- Query active support members joining `SkillProfile` on `SkillProfile.user_id == User.id`.
- Transform `profile.skills` into descriptive strings for `CandidateProfile.skills`:
  ```python
  def _format_skill(skill: Any) -> str:
      if isinstance(skill, dict):
          name = skill.get("name", "")
          prof = skill.get("proficiency")
          return f"{name} ({prof})" if prof else name
      return str(skill)
  ```
- This directly enriches the JSON prompt delivered to OpenAI (e.g. `"skills": ["Python (Expert)", "PostgreSQL (Intermediate)"]`) without altering `CandidateProfile` schema (`skills: list[str]`).
- Because `_gather_candidates` queries the database fresh in each ticket evaluation task, all newly saved profile changes take effect immediately on the next ticket.

### Alternatives Considered
1. **Changing `CandidateProfile.skills` to list of objects in OpenAI client adapter**: Rejected. Would break existing OpenAI prompt fixtures, schema assertions, and downstream serialization without added benefit. Formatting as `"Name (Proficiency)"` delivers optimal semantic comprehension for LLM ranking.

---

## Decision 5: UI/UX Modal Workflows & Constitution Principle IX Compliance (D5)

### Context
Constitution Principle IX mandates:
"Creation and editing of any entity MUST happen in a modal dialog (for quick, simple forms) or on a dedicated route/page (for complex or multi-step forms). Create/edit forms MUST NOT be rendered inline above or inside a list/table view."

### Decision
Provide two complementary modal entry points:
1. **Extended "Edit User" modal (`UserFormModal.tsx`)**:
   - For Super Admins editing user metadata, add a "Skills & Bio" collapsible section or tab.
2. **Quick-Access "Manage Skills" modal (`SkillManagementModal.tsx`)**:
   - A dedicated, lightweight modal dialog focused exclusively on skill tags, proficiency, and bio.
   - Triggerable from row action buttons in `UsersPage.tsx` and `TeamRosterPage.tsx`.
   - Allows Team Leaders and Super Admins to adjust skills in 1 click without touching account roles or teams.
3. **Scannable Preview**:
   - In `UsersPage.tsx` and `TeamDetailPage.tsx`, display up to 3 compact badge chips with a `+N` indicator under the user's name/email.
   - When save succeeds, TanStack Query query keys `["users"]`, `["teams"]`, and `["skill-profile", userId]` are invalidated, updating the table immediately.
