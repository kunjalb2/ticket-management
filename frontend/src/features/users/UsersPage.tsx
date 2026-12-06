import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api, errorDetail, type UserPublic } from "../../api/client";
import { UserFormModal } from "./UserFormModal";
import { SkillManagementModal } from "../skill-profile/SkillManagementModal";
import { Button } from "../../components/ui/Button";
import { SkeletonTable } from "../../components/ui/Skeleton";
import { EmptyState } from "../../components/ui/EmptyState";
import { Pagination } from "../../components/ui/Pagination";
import { useToast } from "../../components/ui/Toast";
import { UserCheck, Search } from "lucide-react";

export default function UsersPage() {
  const queryClient = useQueryClient();
  const { show } = useToast();
  const [searchParams, setSearchParams] = useSearchParams();
  const [error, setError] = useState<string | null>(null);
  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [editingUser, setEditingUser] = useState<UserPublic | null>(null);
  const [managingSkillsUser, setManagingSkillsUser] = useState<UserPublic | null>(null);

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

  const users = useQuery({
    queryKey: ["users", "all"],
    queryFn: async () => {
      const { data, error, response } = await api.GET("/api/users");
      if (error) throw new Error(await errorDetail(response, error));
      return (data ?? []) as UserPublic[];
    },
  });

  const setActive = useMutation({
    mutationFn: async (user: UserPublic) => {
      const { error, response } = await api.PATCH("/api/users/{user_id}", {
        params: { path: { user_id: user.id } },
        body: { is_active: !user.is_active },
      });
      if (error) throw new Error(await errorDetail(response, error));
      return user;
    },
    onSuccess: (u) => {
      setError(null);
      show({
        kind: "success",
        message: `User "${u.full_name}" ${u.is_active ? "deactivated" : "reactivated"}`,
      });
      void queryClient.invalidateQueries({ queryKey: ["users"] });
    },
    onError: (e: Error) => {
      setError(e.message);
      show({ kind: "error", message: e.message });
    },
  });

  const resetPassword = useMutation({
    mutationFn: async (user: UserPublic) => {
      const newPassword = window.prompt(`New password for ${user.email}:`);
      if (!newPassword) return null;
      const { error, response } = await api.POST(
        "/api/users/{user_id}/reset-password",
        { params: { path: { user_id: user.id } }, body: { new_password: newPassword } },
      );
      if (error) throw new Error(await errorDetail(response, error));
      return user;
    },
    onSuccess: (u) => {
      if (!u) return;
      setError(null);
      show({
        kind: "success",
        message: `Password reset for "${u.email}"`,
      });
    },
    onError: (e: Error) => {
      setError(e.message);
      show({ kind: "error", message: e.message });
    },
  });

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-gray-900">Users</h1>
          <p className="text-sm text-gray-500">Manage user accounts, skills, and role assignments</p>
        </div>
        <Button
          variant="primary"
          onClick={() => setIsCreateOpen(true)}
        >
          New User
        </Button>
      </div>

      {error && (
        <p role="alert" className="rounded bg-red-50 p-2 text-sm text-red-600">
          {error}
        </p>
      )}

      {users.isLoading && <SkeletonTable rows={5} columns={5} />}

      {!users.isLoading && (
        <div className="relative">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-gray-400" />
          <input
            aria-label="Search users"
            placeholder="Search users by name or email…"
            value={q}
            onChange={(e) => updateSearch(e.target.value)}
            className="w-full rounded-md border border-gray-300 pl-9 pr-3 py-1.5 text-sm focus:border-blue-500 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
          />
        </div>
      )}

      {!users.isLoading && (users.data?.length ?? 0) === 0 && (
        <EmptyState
          icon={UserCheck}
          title="No users found"
          message="Create your first user to assign roles and manage tickets."
          action={{ label: "New User", onClick: () => setIsCreateOpen(true) }}
        />
      )}

      {(() => {
        const all = users.data ?? [];
        const filtered = all.filter((u) => {
          if (!q) return true;
          const query = q.toLowerCase();
          return (
            u.full_name.toLowerCase().includes(query) ||
            u.email.toLowerCase().includes(query)
          );
        });
        const pageSize = 20;
        const total = filtered.length;
        const paginated = filtered.slice((page - 1) * pageSize, page * pageSize);

        if (!users.isLoading && all.length > 0 && total === 0) {
          return (
            <div className="rounded-lg border border-gray-200 bg-white p-8 text-center text-sm text-gray-500">
              No users matched "{q}".
            </div>
          );
        }

        if (all.length === 0) return null;

        return (
          <div>
            <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-xs">
              <table className="w-full text-left text-sm" aria-label="User table">
                <thead className="bg-gray-50 text-xs uppercase text-gray-500">
                  <tr>
                    <th className="px-4 py-3">Name / Email</th>
                    <th className="px-4 py-3">Role</th>
                    <th className="px-4 py-3">Team</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {paginated.map((u) => (
                    <tr key={u.id} className="hover:bg-gray-50">
                      <td className="px-4 py-3">
                        <div className="font-medium text-gray-900">{u.full_name}</div>
                        <div className="text-xs text-gray-500">{u.email}</div>
                        {u.skills && u.skills.length > 0 && (
                          <div className="mt-1 flex flex-wrap gap-1" aria-label={`Skills for ${u.full_name}`}>
                            {u.skills.slice(0, 3).map((tag) => (
                              <span
                                key={tag}
                                className="inline-flex items-center rounded bg-blue-50 px-1.5 py-0.5 text-[11px] font-medium text-blue-700 border border-blue-200"
                              >
                                {tag}
                              </span>
                            ))}
                            {u.skills.length > 3 && (
                              <span className="inline-flex items-center rounded bg-gray-100 px-1.5 py-0.5 text-[11px] text-gray-600">
                                +{u.skills.length - 3}
                              </span>
                            )}
                          </div>
                        )}
                      </td>
                      <td className="px-4 py-3 text-gray-600">{u.role}</td>
                      <td className="px-4 py-3 text-gray-600">{u.team?.name || "—"}</td>
                      <td className="px-4 py-3">
                        <span
                          className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${
                            u.is_active
                              ? "bg-green-100 text-green-800"
                              : "bg-gray-100 text-gray-800"
                          }`}
                        >
                          {u.is_active ? "active" : "inactive"}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-right space-x-2">
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => setManagingSkillsUser(u)}
                          aria-label={`Manage skills for ${u.full_name}`}
                        >
                          Skills
                        </Button>
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => setEditingUser(u)}
                          aria-label={`Edit user ${u.full_name}`}
                        >
                          Edit
                        </Button>
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => setActive.mutate(u)}
                          aria-label={`${u.is_active ? "Deactivate" : "Reactivate"} user ${u.full_name}`}
                        >
                          {u.is_active ? "Deactivate" : "Reactivate"}
                        </Button>
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => resetPassword.mutate(u)}
                          aria-label={`Reset password for ${u.full_name}`}
                        >
                          Reset pw
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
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
      <UserFormModal
        open={isCreateOpen}
        onClose={() => setIsCreateOpen(false)}
      />

      <UserFormModal
        open={editingUser !== null}
        user={editingUser}
        onClose={() => setEditingUser(null)}
      />

      {/* Quick-Access Manage Skills Modal */}
      {managingSkillsUser && (
        <SkillManagementModal
          open={managingSkillsUser !== null}
          userId={managingSkillsUser.id}
          userName={managingSkillsUser.full_name}
          onClose={() => setManagingSkillsUser(null)}
        />
      )}
    </div>
  );
}
