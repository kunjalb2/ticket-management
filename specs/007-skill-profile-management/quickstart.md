# Quickstart: Skill Profile Management — End-to-End Validation

**Feature**: `007-skill-profile-management` | **Date**: 2026-11-01  

Runnable validation scenarios proving the feature works end-to-end, mapped to the specification's Success Criteria (SC-001…SC-006).

---

## Prerequisites

1. Running backend and frontend development environments.
2. Database up to date with migrations:
   ```bash
   cd backend && alembic upgrade head
   ```
3. Test users provisioned:
   - Super Admin (e.g., `admin@example.com`)
   - Support Team Leader (e.g., `lead@example.com`, leads Support team)
   - Support Team Member 1 (e.g., `member1@example.com`, member of Support team)
   - Dev Team Leader (e.g., `devlead@example.com`, leads Development team)
   - Dev Team Member (e.g., `devmember@example.com`, member of Development team)

---

## Automated Test Verification

Run all unit and integration test suites:

```bash
# Backend pytest suite (API, service permissions, AI integration, audit)
cd backend && pytest

# Backend type verification (strict)
cd backend && mypy app

# Frontend unit and component tests
cd frontend && npm run test

# Frontend type verification (strict)
cd frontend && npx tsc --noEmit
```

---

## Scenario 1: Self-Service Profile Update (SC-001, SC-006)

1. Sign in to the frontend as Support Team Member 1 (`member1@example.com`).
2. Navigate to `/profile` (via navigation bar or user avatar menu).
3. In the "Skills" input, type `Python`, press Enter; type `Docker`, press Enter; type `SQL`, press Enter.
4. Set proficiency for `Python` to "Expert", `Docker` to "Intermediate", and leave `SQL` unrated.
5. In the Bio field, enter: `Full-stack support engineer specializing in containerized backend applications.`
6. Click **Save profile**.
7. **Expected**:
   - A success toast/message confirms "Profile saved."
   - Reload the page (`F5`); verify all 3 tags, their proficiencies, and the bio text are retained verbatim.
   - Total interaction time is under 30 seconds (SC-001).

---

## Scenario 2: Delegated Permissions & Scope Enforcement (SC-002)

1. Sign in as Support Team Leader (`lead@example.com`).
2. Navigate to `/users` or `/roster`.
3. Locate `member1@example.com` (member of Support team).
4. Click **Manage Skills** on their row. Add tag `PostgreSQL` (Proficiency: "Intermediate") and click Save.
   - **Expected**: Save succeeds; the modal closes and the preview updates.
5. Attempt unauthorized access:
   - As Support Team Leader, attempt to access the skill editor for `devmember@example.com` (member of a different team, Development).
   - **Expected**: Action is disabled or returns `403 Forbidden` with a message that you are not authorized to manage skills for this user (SC-002).
6. Sign in as standard member `member1@example.com` and attempt to call `PUT /api/users/{devmember_id}/skill-profile`.
   - **Expected**: Rejected immediately with `403 Forbidden`.

---

## Scenario 3: Real-Time UI Preview in User List (SC-003)

1. Sign in as Super Admin (`admin@example.com`) and navigate to `/users`.
2. Locate `member1@example.com`.
3. **Expected**: In the user table under the user's name/email, compact skill badges (`Python`, `Docker`, `SQL`, `PostgreSQL`) are visibly rendered.
4. Click **Manage Skills** for `member1@example.com`.
5. Remove `SQL` and click **Save**.
6. **Expected**: Modal closes, and the row immediately updates to remove `SQL` in under 1 second without a browser reload (SC-003).

---

## Scenario 4: Downstream AI Ticket Assignment Integration (SC-004)

1. Ensure Support Team Member 1 has the skill `Kubernetes` added to their profile.
2. As a customer or authenticated creator, submit a new ticket with Category "Support" and Description: `Need urgent assistance debugging Kubernetes pod ingress networking errors.`
3. Trigger the AI assignment evaluation.
4. **Expected**:
   - The AI ticket assignment engine retrieves candidates using the unified skill profile.
   - Support Member 1's profile includes `Kubernetes` in candidate input.
   - The recommendation reasoning references `Kubernetes` and selects or ranks Support Member 1 (SC-004).

---

## Scenario 5: Audit Trail Verification (SC-005)

1. Inspect the audit trail for `member1@example.com` via `GET /api/users/{member1_id}/history` (or the user details activity section).
2. **Expected**:
   - Every skill change performed in Scenarios 1, 2, and 3 is present in the chronological history list.
   - Each audit item includes the correct `actor_id` (e.g., `lead@example.com` or `admin@example.com`), timestamp, and detail payload detailing skills added or removed (SC-005).
