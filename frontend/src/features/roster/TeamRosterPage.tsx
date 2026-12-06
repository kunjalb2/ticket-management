import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, errorDetail, type MemberPublic } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import { Card } from "../../components/ui/Card";
import { Button } from "../../components/ui/Button";
import { SkeletonTable } from "../../components/ui/Skeleton";
import { SkillManagementModal } from "../skill-profile/SkillManagementModal";

interface TeamOption {
  id: number;
  name: string;
}

/**
 * Leader: rosters of teams they lead (FR-013, via /api/teams/led).
 * Super Admin: any team via the admin teams list.
 * The server verifies scope on every request (FR-012/FR-014).
 * Team leaders can manage skills directly from their roster (feature 007).
 */
export default function RosterPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "super_admin";
  const [teamId, setTeamId] = useState<number | null>(null);
  const [managingMember, setManagingMember] = useState<MemberPublic | null>(null);

  const teams = useQuery({
    queryKey: ["roster", isAdmin ? "all-teams" : "led-teams"],
    queryFn: async (): Promise<TeamOption[]> => {
      const { data, error } = isAdmin
        ? await api.GET("/api/teams")
        : await api.GET("/api/teams/led");
      if (error) throw new Error("Failed to load teams");
      return (data ?? []) as TeamOption[];
    },
  });

  const options = teams.data;
  const effectiveTeamId = teamId ?? options?.[0]?.id ?? null;

  const members = useQuery({
    queryKey: ["roster", "members", effectiveTeamId],
    queryFn: async (): Promise<MemberPublic[]> => {
      const { data, error, response } = await api.GET(
        "/api/teams/{team_id}/members",
        { params: { path: { team_id: effectiveTeamId! } } },
      );
      if (error) throw new Error(await errorDetail(response, error));
      return (data ?? []) as MemberPublic[];
    },
    enabled: effectiveTeamId !== null,
  });

  if (teams.isPending) {
    return <p className="text-gray-500">Loading your teams…</p>;
  }

  return (
    <Card elev="raised" className="mx-auto max-w-3xl">
      <div className="mb-4 flex items-center justify-between border-b border-gray-100 pb-4">
        <h2 className="text-lg font-bold text-gray-900">Team roster</h2>
        <select
          aria-label="Choose team"
          value={effectiveTeamId ?? ""}
          onChange={(e) => setTeamId(Number(e.target.value))}
          className="rounded border border-gray-300 px-3 py-1.5 text-sm focus:border-blue-500 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
        >
          {options?.map((t) => (
            <option key={t.id} value={t.id}>
              {t.name}
            </option>
          ))}
        </select>
      </div>

      {members.isPending && <SkeletonTable rows={4} columns={4} />}
      {members.isError && (
        <p role="alert" className="text-sm text-red-600">
          {(members.error as Error).message}
        </p>
      )}

      {members.data && (
        <div className="overflow-hidden rounded-lg border border-gray-200">
          <table className="w-full text-left text-sm" aria-label="Member list">
            <thead className="bg-gray-50 text-xs uppercase text-gray-500">
              <tr>
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {members.data.map((m) => (
                <tr key={m.id} className="hover:bg-gray-50">
                  <td className="px-4 py-3 font-medium text-gray-900">{m.full_name}</td>
                  <td className="px-4 py-3 text-gray-600">{m.email}</td>
                  <td className="px-4 py-3 text-gray-600">{m.role}</td>
                  <td className="px-4 py-3 text-right">
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => setManagingMember(m)}
                      aria-label={`Manage skills for ${m.full_name}`}
                    >
                      Skills
                    </Button>
                  </td>
                </tr>
              ))}
              {members.data.length === 0 && (
                <tr>
                  <td colSpan={4} className="px-4 py-6 text-center text-gray-500">
                    No members yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      {managingMember && (
        <SkillManagementModal
          open={managingMember !== null}
          userId={managingMember.id}
          userName={managingMember.full_name}
          onClose={() => setManagingMember(null)}
        />
      )}
    </Card>
  );
}
