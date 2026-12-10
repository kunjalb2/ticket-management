import { api, type Role } from "../../api/client";

export interface SupportTeam {
  id: number;
}

function pickSupport(
  teams: { id: number; name: string }[] | undefined,
): SupportTeam | null {
  const support = (teams ?? []).find(
    (t) => t.name.toLowerCase() === "support",
  );
  return support ? { id: support.id } : null;
}

/**
 * Locate the "Support" team for the current caller without hitting endpoints
 * the caller cannot read. `GET /api/teams` is Super Admin-only (feature-001
 * contract), so a team leader discovers the team through `GET /api/teams/led`
 * instead — the leader of Support always finds it there (same role-branch as
 * TeamRosterPage). Returns null when the caller sees no Support team or the
 * lookup fails; the server re-validates every downstream call.
 */
export async function findSupportTeam(
  role: Role | null | undefined,
): Promise<SupportTeam | null> {
  if (role === "super_admin") {
    const teams = await api.GET("/api/teams");
    if (teams.error) return null;
    return pickSupport(teams.data);
  }
  const led = await api.GET("/api/teams/led");
  if (led.error) return null;
  return pickSupport(led.data);
}
