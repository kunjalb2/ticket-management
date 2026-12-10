# Bug Assessment: Ticket detail page assignment dropdown fails with 403 on GET /api/teams for Support Team Leader

- **Slug**: ticket-detail-teams-403
- **Created**: 2026-12-10
- **Source**: pasted text
- **Verdict**: valid
- **Severity**: medium

## Report (verbatim or summarized)

> We found an issue on Ticket detail page, http://localhost:5173/tickets/27. We call
> http://localhost:5173/api/teams API to get the other team member and it's giving me
> 403 error. I am logged in with devendra.patel@ticket.local user.
> `INFO: 127.0.0.1:55047 - "GET /api/teams HTTP/1.1" 403 Forbidden`
> Please check & fix this.

## Symptom

On the ticket detail page, the assignee dropdown fails to load for the signed-in user:
the frontend's `useSupportMembers` hook calls `GET /api/teams`, which the backend
restricts to Super Admin only, so a Support Team Leader receives 403 and the dropdown
shows no members. Expected: a Support Team Leader (a first-class assigner per feature
003's FR-011/FR-012) sees the Support member list and can assign/reassign.

## Reproduction

1. Sign in as a user who leads the Support team (reported: `devendra.patel@ticket.local`
   — [NEEDS CLARIFICATION: exact role, inferred `team_leader` of the Support team from
   the code path below; the 403 cannot fire for `super_admin` and the hook is disabled
   for members]).
2. Open any assignable ticket's detail page, e.g. `/tickets/27`.
3. Observe `GET /api/teams → 403` in the backend log; the "Assignment" section renders
   (because `canAssign` is true) but its "Select Support member…" dropdown is empty /
   the query fails with "Failed to load teams".

## Suspected Code Paths

- `frontend/src/features/tickets/TicketDetail.tsx:54-72` — `useSupportMembers` fetches
  `GET /api/teams` to locate the "Support" team, then `GET /api/teams/{team_id}/members`.
  It is enabled only when `canAssign` (`TicketDetail.tsx:100-101`) — Super Admin or
  Support team leader.
- `backend/app/api/teams.py:34-41` — `GET /api/teams` is gated to
  `require_role(UserRole.super_admin)`; a team leader gets 403 here. This is the
  feature-001 contract ("Team management endpoints — Super Admin only").
- `backend/app/api/members.py:16-36` — `GET /api/teams/{team_id}/members` allows
  super_admin or the leader of that specific team, so the **second** call in the hook
  would succeed for a Support leader; only the first call (`GET /api/teams`) is the 403.
- `backend/app/api/teams.py:44-51` — `GET /api/teams/led` requires `team_leader` role
  and returns the teams the caller leads; this is the leader-accessible way to find the
  Support team.
- `frontend/src/features/tickets/ApprovalsQueue.tsx:53-63` — same latent pattern:
  `approverConfigured` also calls `GET /api/teams`; for a leader it 403s, the error is
  swallowed (`if (teams.error) return false`), and the page incorrectly shows
  "No designated approver is configured (no active Support team)".

## Root Cause Hypothesis

Confidence: **high**. The frontend assignment flow was built assuming the caller can
read `GET /api/teams`, which is Super Admin-only by the feature-001 contract. Feature
003 legitimately grants assignment rights to the Support Team Leader, but the leader
reaches the assignee list through an admin-only endpoint. The members endpoint
(`members.py`) already has the right leader-scoped authorization; only the
team-discovery call is wrong for the leader role. The role of the reporting user is
inferred, not verified — but the 403 trace plus the `enabled` gating in
`TicketDetail.tsx` leaves no other reachable path.

## Proposed Remediation

**Preferred** (frontend-only; no contract or schema change): in `useSupportMembers`,
branch the team-discovery call on role:

- `super_admin` → keep `GET /api/teams` (works today).
- `team_leader` → call `GET /api/teams/led` (leader-accessible) and look for the
  "support" team among the led teams; a Support leader's led list contains it by
  definition of `canAssign`.

Both branches then proceed with the existing `GET /api/teams/{team_id}/members` call,
which `members.py` already authorizes for the leader of that team. Apply the same
role-branch to `ApprovalsQueue.tsx`'s `approverConfigured` query (extract a small
shared helper, e.g. `features/tickets/supportTeam.ts`, returning the Support team id
or `null` for the current user) so leaders also stop getting silent 403s and the
spurious "no approver configured" banner. Regenerate nothing on the backend; the
OpenAPI contract is untouched.

**Alternatives**:

- Backend: relax `GET /api/teams` to allow `team_leader` — rejected: it widens the
  feature-001 contract ("Team management endpoints — Super Admin only") beyond what
  any spec authorizes, requiring a spec/contract change for a problem the existing
  `/api/teams/led` endpoint already solves.
- Backend: add a leader-scoped "my assignable members" endpoint — rejected as
  redundant: `/api/teams/led` + `/api/teams/{id}/members` already compose correctly.

**Files likely to change**:

- `frontend/src/features/tickets/TicketDetail.tsx` (`useSupportMembers`)
- `frontend/src/features/tickets/ApprovalsQueue.tsx` (`approverConfigured`)
- new `frontend/src/features/tickets/supportTeam.ts` (shared discovery helper) — optional
- `frontend/src/features/tickets/TicketDetail.test.tsx`, `ApprovalsQueue.test.tsx` (tests)

**Tests to add or update**:

- TicketDetail test: as a Support team leader, the assignee dropdown loads members
  using `/api/teams/led` (no `GET /api/teams` request is made, no 403).
- TicketDetail test: as Super Admin, behavior unchanged (uses `/api/teams`).
- ApprovalsQueue test: as a leader, no spurious "No designated approver is configured"
  banner and no `GET /api/teams` call.
- Per constitution, the regression tests land with the fix in `/speckit-bug-fix`.

## Risks & Considerations

- Low risk: frontend-only, no API/schema/migration changes; `npm run generate-api`
  not needed since endpoints used already exist in the schema.
- A leader who can assign but does not lead an active "support"-named team now gets an
  empty dropdown — same as today's Super Admin behavior when no Support team exists.
- `canAssign`'s team check uses `user.team.name` (single membership) rather than
  `led_teams`; out of scope for this fix but worth noting for the fix author.
- Team-name matching is hardcoded lowercase `"support"` in both call sites — keep the
  helper consistent to avoid drift.

## Open Questions

- [NEEDS CLARIFICATION: exact role/team of `devendra.patel@ticket.local` — inferred
  Support Team Leader; confirm during `/speckit-bug-test` reproduction.]
