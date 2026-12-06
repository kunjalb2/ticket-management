import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api, errorDetail, type Team } from "../../api/client";
import { TeamFormModal } from "./TeamFormModal";
import { Button } from "../../components/ui/Button";
import { SkeletonCards } from "../../components/ui/Skeleton";
import { EmptyState } from "../../components/ui/EmptyState";
import { Pagination } from "../../components/ui/Pagination";
import { Users, Search } from "lucide-react";

export default function TeamsPage({ openCreate = false }: { openCreate?: boolean } = {}) {
  const queryClient = useQueryClient();
  const [searchParams, setSearchParams] = useSearchParams();
  const [error, setError] = useState<string | null>(null);
  const [isCreateOpen, setIsCreateOpen] = useState(openCreate);
  const [editingTeam, setEditingTeam] = useState<Team | null>(null);

  const q = searchParams.get("q") ?? "";
  const pageParam = Number(searchParams.get("page") ?? 1);
  const page = !isNaN(pageParam) && pageParam >= 1 ? pageParam : 1;

  function updateSearch(newQ: string) {
    const next = new URLSearchParams(searchParams);
    if (newQ.trim()) {
      next.set("q", newQ.trim());
    } else {
      next.delete("q");
    }
    next.set("page", "1");
    setSearchParams(next, { replace: true });
  }

  function setPage(newPage: number) {
    const next = new URLSearchParams(searchParams);
    if (newPage > 1) {
      next.set("page", String(newPage));
    } else {
      next.delete("page");
    }
    setSearchParams(next, { replace: true });
  }

  const teams = useQuery({
    queryKey: ["teams"],
    queryFn: async () => {
      const { data, error, response } = await api.GET("/api/teams");
      if (error) throw new Error(await errorDetail(response, error));
      return (data ?? []) as Team[];
    },
  });

  const setActive = useMutation({
    mutationFn: async (team: Team) => {
      const { error, response } = team.is_active
        ? await api.POST("/api/teams/{team_id}/deactivate", {
            params: { path: { team_id: team.id } },
          })
        : await api.POST("/api/teams/{team_id}/reactivate", {
            params: { path: { team_id: team.id } },
          });
      if (error) throw new Error(await errorDetail(response, error));
    },
    onSuccess: () => {
      setError(null);
      void queryClient.invalidateQueries({ queryKey: ["teams"] });
    },
    onError: (e: Error) => setError(e.message),
  });

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-gray-900">Teams</h1>
          <p className="text-sm text-gray-500">Manage organization teams and assignments</p>
        </div>
        <Button
          variant="primary"
          onClick={() => setIsCreateOpen(true)}
        >
          New Team
        </Button>
      </div>

      {error && (
        <p role="alert" className="rounded bg-red-50 p-2 text-sm text-red-600">
          {error}
        </p>
      )}

      {teams.isLoading && <SkeletonCards count={3} />}

      {!teams.isLoading && (
        <div className="relative">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-gray-400" />
          <input
            aria-label="Search teams"
            placeholder="Search teams by name…"
            value={q}
            onChange={(e) => updateSearch(e.target.value)}
            className="w-full rounded-md border border-gray-300 pl-9 pr-3 py-1.5 text-sm focus:border-blue-500 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
          />
        </div>
      )}

      {!teams.isLoading && (teams.data?.length ?? 0) === 0 && (
        <EmptyState
          icon={Users}
          title="No teams yet"
          message="Create your first team to organize users."
          action={{ label: "New Team", onClick: () => setIsCreateOpen(true) }}
        />
      )}

      {(() => {
        const all = teams.data ?? [];
        const filtered = all.filter((t) =>
          !q ? true : t.name.toLowerCase().includes(q.toLowerCase())
        );
        const pageSize = 20;
        const total = filtered.length;
        const paginated = filtered.slice((page - 1) * pageSize, page * pageSize);

        if (!teams.isLoading && all.length > 0 && total === 0) {
          return (
            <div className="rounded-lg border border-gray-200 bg-white p-8 text-center text-sm text-gray-500">
              No teams matched "{q}".
            </div>
          );
        }

        return (
          <div>
            <ul className="space-y-3" aria-label="Team list">
              {paginated.map((team) => (
                <li key={team.id} className="rounded-lg border border-gray-200 bg-white p-5 shadow-xs">
                  <div className="flex items-center justify-between">
                    <div>
                      <span className="font-semibold text-gray-900">{team.name}</span>
                      {!team.is_active && (
                        <span className="ml-2 rounded bg-gray-200 px-2 py-0.5 text-xs text-gray-600">
                          inactive
                        </span>
                      )}
                      {team.description && (
                        <p className="text-sm text-gray-500">{team.description}</p>
                      )}
                      <p className="mt-1 text-sm text-gray-600">
                        Leaders:{" "}
                        {team.leaders.length === 0
                          ? "none"
                          : team.leaders.map((l) => l.full_name).join(", ")}{" "}
                        · {team.member_count} member
                        {team.member_count === 1 ? "" : "s"}
                      </p>
                    </div>
                    <div className="flex gap-2 text-sm">
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => setEditingTeam(team)}
                        aria-label={`Edit team ${team.name}`}
                      >
                        Edit
                      </Button>
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => setActive.mutate(team)}
                        aria-label={`${team.is_active ? "Deactivate" : "Reactivate"} team ${team.name}`}
                      >
                        {team.is_active ? "Deactivate" : "Reactivate"}
                      </Button>
                    </div>
                  </div>
                  <TeamLeaders team={team} />
                </li>
              ))}
            </ul>
            <Pagination
              page={page}
              pageSize={pageSize}
              total={total}
              onPageChange={setPage}
            />
          </div>
        );
      })()}

      {/* Modals for Create and Edit */}
      <TeamFormModal
        open={isCreateOpen}
        onClose={() => setIsCreateOpen(false)}
      />

      <TeamFormModal
        open={editingTeam !== null}
        team={editingTeam}
        onClose={() => setEditingTeam(null)}
      />
    </div>
  );
}

function TeamLeaders({ team }: { team: Team }) {
  const queryClient = useQueryClient();
  const [selectedUser, setSelectedUser] = useState("");
  const [error, setError] = useState<string | null>(null);

  const users = useQuery({
    queryKey: ["users"],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/users");
      if (error) return [];
      return data ?? [];
    },
  });

  const assignLeader = useMutation({
    mutationFn: async (userId: number) => {
      const { error, response } = await api.POST(
        "/api/teams/{team_id}/leaders",
        {
          params: { path: { team_id: team.id } },
          body: { user_id: userId },
        },
      );
      if (error) throw new Error(await errorDetail(response, error));
    },
    onSuccess: () => {
      setSelectedUser("");
      setError(null);
      void queryClient.invalidateQueries({ queryKey: ["teams"] });
    },
    onError: (e: Error) => setError(e.message),
  });

  const removeLeader = useMutation({
    mutationFn: async (userId: number) => {
      const { error, response } = await api.DELETE(
        "/api/teams/{team_id}/leaders/{user_id}",
        {
          params: { path: { team_id: team.id, user_id: userId } },
        },
      );
      if (error) throw new Error(await errorDetail(response, error));
    },
    onSuccess: () => {
      setError(null);
      void queryClient.invalidateQueries({ queryKey: ["teams"] });
    },
    onError: (e: Error) => setError(e.message),
  });

  return (
    <div className="mt-3 border-t pt-2 text-xs">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-gray-500">Add leader:</span>
        <select
          aria-label="Choose leader to add"
          value={selectedUser}
          onChange={(e) => setSelectedUser(e.target.value)}
          className="rounded border px-2 py-1"
        >
          <option value="">Choose user…</option>
          {users.data
            ?.filter((u) => !team.leaders.some((l) => l.id === u.id))
            .map((u) => (
              <option key={u.id} value={u.id}>
                {u.full_name}
              </option>
            ))}
        </select>
        <Button
          size="sm"
          variant="secondary"
          onClick={() => {
            if (selectedUser) assignLeader.mutate(Number(selectedUser));
          }}
          disabled={!selectedUser || assignLeader.isPending}
        >
          Assign
        </Button>
      </div>
      {error && <p className="mt-1 text-red-600">{error}</p>}
      {team.leaders.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1">
          {team.leaders.map((l) => (
            <span
              key={l.id}
              className="inline-flex items-center gap-1 rounded bg-gray-100 px-2 py-0.5 text-gray-700"
            >
              {l.full_name}
              <button
                onClick={() => removeLeader.mutate(l.id)}
                className="text-gray-400 hover:text-red-600"
                title="Remove leader"
                aria-label={`Remove leader ${l.full_name}`}
              >
                ×
              </button>
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
