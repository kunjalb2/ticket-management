# Bug Fix: Ticket detail assignment dropdown 403 on GET /api/teams for Support Team Leader

- **Slug**: ticket-detail-teams-403
- **Fixed**: 2026-12-10
- **Assessment**: ./assessment.md
- **Status**: applied

## Summary

Support-team discovery is now role-aware: a shared `findSupportTeam` helper uses
`GET /api/teams` for Super Admins and `GET /api/teams/led` for team leaders, so a
Support Team Leader loading the ticket detail page no longer gets 403 from the
Super Admin-only `GET /api/teams`, and the assignee dropdown now populates. The
same fix removes the silent 403 and spurious "No designated approver is
configured" banner for leaders on the Approvals queue.

## Changes

| File | Change | Notes |
|------|--------|-------|
| `frontend/src/features/tickets/supportTeam.ts` | added | Shared `findSupportTeam(role)` discovery helper; mirrors the existing role-branch precedent in `TeamRosterPage.tsx` |
| `frontend/src/features/tickets/TicketDetail.tsx` | modified | `useSupportMembers` uses the helper instead of calling `GET /api/teams` directly; member fetch via `/api/teams/{team_id}/members` unchanged (already leader-authorized) |
| `frontend/src/features/tickets/ApprovalsQueue.tsx` | modified | `approverConfigured` uses the helper; `api` import removed (now unused) |
| `frontend/src/features/tickets/TicketDetail.test.tsx` | added tests | Leader path (uses `/api/teams/led`, never `/api/teams`, dropdown populated, super_admin filtered) + admin path unchanged |
| `frontend/src/features/tickets/ApprovalsQueue.test.tsx` | added tests | Leader path (no admin-only call, no spurious banner) + leader without Support team still sees banner |

## Diff Highlights

```ts
// supportTeam.ts
export async function findSupportTeam(role: Role | null | undefined) {
  if (role === "super_admin") {
    const teams = await api.GET("/api/teams");
    if (teams.error) return null;
    return pickSupport(teams.data);
  }
  const led = await api.GET("/api/teams/led");
  if (led.error) return null;
  return pickSupport(led.data);
}
```

```ts
// TicketDetail.tsx — useSupportMembers queryFn now starts with:
const support = await findSupportTeam(role);
if (!support) return [];
// then the unchanged GET /api/teams/{team_id}/members call
```

## Tests Added or Updated

- `TicketDetail.test.tsx` › assignee dropdown team discovery › a Support team leader discovers the team via `/api/teams/led` and never calls the admin-only `/api/teams` — pins the regression (dropdown populated, `super_admin` filtered out).
- `TicketDetail.test.tsx` › a Super Admin still discovers the Support team via `/api/teams` — admin behavior unchanged.
- `ApprovalsQueue.test.tsx` › a team leader checks the approver via `/api/teams/led` without the admin-only `/api/teams` and sees no spurious banner — pins the latent ApprovalsQueue 403.
- `ApprovalsQueue.test.tsx` › a leader without a Support team still sees the no-approver banner — preserves the legitimate banner case.

## Local Verification

- Commands run:
  - `npx vitest run src/features/tickets/TicketDetail.test.tsx src/features/tickets/ApprovalsQueue.test.tsx` → **10/10 passed**.
  - `npx tsc --noEmit` → **clean**.
  - `npm run test` (full suite) → **243/244 passed**; the single failure is `TicketBoardPage.test.tsx:469`, the known pre-existing flake from CLAUDE.md — it passes on isolated retry (17/17), and the board module has no references to `/api/teams` or `supportTeam.ts`, so it is unrelated to this change.
- Manual checks: not performed (needs a running stack; delegated to `/speckit-bug-test`, which should reproduce with the `devendra.patel@ticket.local` Support-leader account on `/tickets/27`).

## Deviations from Assessment

None of substance. Two minor notes:

- Discovery failure (no Support team visible / lookup error) now yields an empty
  member list instead of throwing "Failed to load teams" — a gentler behavior
  consistent with the previous ApprovalsQueue handling; the assessment's
  "Files likely to change" and remediation shape are otherwise followed exactly.
- Scope stayed within the assessment's file list, including the optional
  shared-helper extraction.

## Follow-ups

- Confirm `devendra.patel@ticket.local` is indeed the Support team leader
  (assessment's open question) during `/speckit-bug-test` reproduction.
- The `canAssign` gate checks `user.team.name` (single membership) rather than
  `led_teams`; harmless here but a possible future mismatch for a leader who
  leads Support without being its member — candidate for a separate spec change.
- The hardcoded lowercase `"support"` team-name match now lives in one place
  (`supportTeam.ts`); if it ever becomes configurable, change it there only.
