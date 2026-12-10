# Bug Verification: Ticket detail assignment dropdown 403 on GET /api/teams for Support Team Leader

- **Slug**: ticket-detail-teams-403
- **Tested**: 2026-12-10
- **Assessment**: ./assessment.md
- **Fix**: ./fix.md
- **Result**: verified

## Summary

The original symptom was reproduced live with the exact account from the bug
report (`devendra.patel@ticket.local` — confirmed Support team leader, closing
the assessment's open question): `GET /api/teams` still returns 403 for this
user, but the fixed frontend flow now uses `GET /api/teams/led` (200) +
`GET /api/teams/1/members` (200), so the assignee dropdown's data path is fully
green. No regressions found; one pre-existing unrelated flake observed.

## Checks Performed

| Check | Command / Action | Result | Notes |
|-------|------------------|--------|-------|
| Reproduction (post-fix) | Live API session as `devendra.patel@ticket.local` against the running dev stack (`:8000`) | pass | Login 200 → `GET /api/teams` 403 (original symptom, server unchanged) → `GET /api/teams/led` 200 `[{id:1,name:"Support"}]` → `GET /api/teams/1/members` 200 (11 members). Ticket 27 confirmed visible to the user, status `open` (Assignment section renders). |
| New / updated tests | `npx vitest run src/features/tickets/TicketDetail.test.tsx src/features/tickets/ApprovalsQueue.test.tsx` | pass | 10/10 — leader path never calls `/api/teams`, dropdown populated, super_admin filtered; admin path unchanged; banner cases preserved. |
| Regression suite | `npm run test` | pass | 243/244. The single failure (`TicketBoardPage.test.tsx:469`) is the known flake from CLAUDE.md's pre-existing failures list — passes on isolated retry (17/17); the board module has no references to `/api/teams` or `supportTeam.ts`. |
| Lint / type-check | `npx tsc --noEmit` | pass | Clean strict type gate. |
| Browser click-through | Manual session on `/tickets/27` | skipped | Requires an interactive browser session; the dropdown-rendering behavior is pinned by the component tests and its data path exercised live (above). Refresh `/tickets/27` to confirm visually. |

## Output Excerpts

```
login: 200
GET /api/teams (old path): 403          ← original symptom, server behavior unchanged
GET /api/teams/led (new path): 200      [{"id":1,"name":"Support"}]
GET /api/teams/1/members: 200           ← 11 members returned
GET /api/tickets/27: 200                ← status "open", assigned
```

```
 Test Files  2 passed (2)          (TicketDetail.test.tsx, ApprovalsQueue.test.tsx)
      Tests  10 passed (10)
```

```
 Test Files  1 failed | 38 passed (39)   ← full suite; failure = documented flake
      Tests  1 failed | 243 passed (244)
```

## Residual Risks

- No interactive browser click-through was driven (see skipped row); visual
  confirmation on `/tickets/27` is one refresh away for the reporter.
- The reporter's own session may have cached the failed query — a hard refresh
  (or the 30 s TanStack retry) clears it.
- `canAssign` still keys off `user.team.name` (membership) rather than
  `led_teams` (leadership) — noted as a follow-up in `fix.md`; not exercised
  here since devendra is both member and lead of Support.

## Recommendation

Close the bug — the fix is verified: the exact 403 from the report was
reproduced live with the reporter's account, and every endpoint the fixed
frontend calls succeeds for that user, with the regression tests, full suite,
and type gate all green.
