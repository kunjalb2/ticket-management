# HTTP API Contract: Skill Profile Management

**Feature**: `007-skill-profile-management` | **Date**: 2026-11-01  

Authoritative contract for frontend ↔ backend interaction (Constitution Principle IV). The live OpenAPI schema at `/openapi.json` reflects these routes, and frontend TypeScript definitions in `frontend/src/api/` derive from it.

---

## Shared Schemas

### SkillItem
```json
{
  "name": "Python",
  "proficiency": "Expert"
}
```
- `name`: string (1..50 characters, non-blank, trimmed)
- `proficiency`: string enum (`Beginner`, `Intermediate`, `Expert`) or `null`

### SkillProfileIn
```json
{
  "skills": [
    { "name": "Python", "proficiency": "Expert" },
    { "name": "Docker", "proficiency": "Intermediate" }
  ],
  "years_experience": 4,
  "bio": "Full-stack engineer with 4 years specializing in backend architecture."
}
```
- `skills`: array of `SkillItem` (0..50 items). Empty list is valid. Case-insensitive duplicates rejected.
- `years_experience`: integer (0..50, optional, defaults to 0).
- `bio`: string (0..5000 chars, optional, defaults to empty string).

### SkillProfileOut
```json
{
  "user_id": 12,
  "skills": [
    { "name": "Python", "proficiency": "Expert" },
    { "name": "Docker", "proficiency": "Intermediate" }
  ],
  "years_experience": 4,
  "bio": "Full-stack engineer with 4 years specializing in backend architecture.",
  "updated_at": "2026-11-01T14:30:00Z"
}
```

### UserHistoryItemOut
```json
{
  "id": 105,
  "user_id": 12,
  "actor_id": 1,
  "actor_name": "Admin User",
  "event_type": "skill_profile_updated",
  "detail": {
    "skills_added": ["Docker (Intermediate)"],
    "skills_removed": ["PHP"],
    "bio_changed": false
  },
  "created_at": "2026-11-01T14:30:00Z"
}
```

---

## Endpoints

### 1. Self-Service Profile

#### `GET /api/me/skill-profile`
* **Access**: Any authenticated user.
* **Description**: Returns the current user's skill profile. If the user has not yet initialized a profile, returns an empty profile with empty skills array.
* **Response**:
  * `200 OK`: `SkillProfileOut`
  * `401 Unauthorized`: Not authenticated.

#### `PUT /api/me/skill-profile`
* **Access**: Any authenticated user.
* **Description**: Creates or updates the current user's skill profile. Automatically generates an audit log entry in `user_history` with `actor_id = current_user.id` and `user_id = current_user.id`.
* **Request Body**: `SkillProfileIn`
* **Response**:
  * `200 OK`: `SkillProfileOut`
  * `400 Bad Request`: Validation failure (duplicate tags, tag length > 50 chars, bio > 5000 chars).
  * `401 Unauthorized`: Not authenticated.

---

### 2. Delegated User Profile Management

#### `GET /api/users/{user_id}/skill-profile`
* **Access**:
  * Target user themself (`current_user.id == user_id`).
  * Super Admin (`current_user.role == 'super_admin'`).
  * Team Leader of the target user's team (`target_user.team_id` in caller's led teams).
* **Description**: Fetches the skill profile for the specified user.
* **Response**:
  * `200 OK`: `SkillProfileOut`
  * `401 Unauthorized`: Not authenticated.
  * `403 Forbidden`: Caller lacks permission to view the target user's profile.
  * `404 Not Found`: Target user does not exist.

#### `PUT /api/users/{user_id}/skill-profile`
* **Access**:
  * Target user themself (`current_user.id == user_id`).
  * Super Admin (`current_user.role == 'super_admin'`).
  * Team Leader of the target user's team (`target_user.team_id` in caller's led teams).
* **Description**: Updates the skill profile for the specified user. Generates an audit record with `actor_id = current_user.id` and `user_id = target_user.id`.
* **Request Body**: `SkillProfileIn`
* **Response**:
  * `200 OK`: `SkillProfileOut`
  * `400 Bad Request`: Validation failure (duplicate tags, string bounds).
  * `401 Unauthorized`: Not authenticated.
  * `403 Forbidden`: Caller lacks permission to edit the target user's profile.
  * `404 Not Found`: Target user does not exist.

---

### 3. User History & Audit Trail

#### `GET /api/users/{user_id}/history`
* **Access**:
  * Target user themself (`current_user.id == user_id`).
  * Super Admin (`current_user.role == 'super_admin'`).
  * Team Leader of the target user's team.
* **Description**: Returns chronological audit history events for the target user.
* **Response**:
  * `200 OK`: `list[UserHistoryItemOut]` (ordered newest to oldest).
  * `401 Unauthorized`: Not authenticated.
  * `403 Forbidden`: Caller lacks permission.
  * `404 Not Found`: Target user does not exist.

---

### 4. Extended User Listings

#### `GET /api/users` & `GET /api/users/{user_id}`
* **Model update**: `UserPublic` response object includes compact skill preview tags:
  ```json
  {
    "id": 12,
    "full_name": "Jane Doe",
    "email": "jane@example.com",
    "role": "team_member",
    "team": { "id": 2, "name": "Support" },
    "is_active": true,
    "skills": ["Python", "Docker", "SQL"]
  }
  ```
  Enables instant display of skill badges without secondary network roundtrips per row.
