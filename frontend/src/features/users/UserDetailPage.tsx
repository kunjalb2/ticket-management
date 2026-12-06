import { useState } from "react";
import { useParams, Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, type SkillItem, type SkillProfile, type UserHistoryItem, type UserPublic } from "../../api/client";
import { NotFoundState } from "../../components/NotFoundState";
import { Card } from "../../components/ui/Card";
import { Button } from "../../components/ui/Button";
import { Skeleton } from "../../components/ui/Skeleton";
import { SkillManagementModal } from "../skill-profile/SkillManagementModal";
import { formatDate } from "../../lib/format";

export default function UserDetailPage() {
  const { id } = useParams<{ id: string }>();
  const userId = id ? Number(id) : NaN;
  const [isSkillModalOpen, setIsSkillModalOpen] = useState(false);

  const { data: user, isLoading, isError } = useQuery({
    queryKey: ["users", userId],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/users/{user_id}", {
        params: { path: { user_id: userId } },
      });
      if (error) throw new Error("User not found");
      return data as UserPublic;
    },
    enabled: !isNaN(userId),
  });

  const skillProfile = useQuery({
    queryKey: ["skill-profile", userId],
    queryFn: async (): Promise<SkillProfile | null> => {
      const { data, error } = await api.GET("/api/users/{user_id}/skill-profile", {
        params: { path: { user_id: userId } },
      });
      if (error) return null;
      return data as SkillProfile;
    },
    enabled: !isNaN(userId),
  });

  const historyQuery = useQuery({
    queryKey: ["user-history", userId],
    queryFn: async (): Promise<UserHistoryItem[]> => {
      const { data, error } = await api.GET("/api/users/{user_id}/history", {
        params: { path: { user_id: userId } },
      });
      if (error) return [];
      return (data ?? []) as UserHistoryItem[];
    },
    enabled: !isNaN(userId),
  });

  if (isNaN(userId) || isError) {
    return (
      <NotFoundState
        title="User Not Found"
        message="The requested user does not exist or has been deleted."
        backTo="/users"
        backLabel="Back to Users"
      />
    );
  }

  if (isLoading || !user) {
    return (
      <div className="mx-auto max-w-2xl space-y-4 p-8">
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-3/4" />
      </div>
    );
  }

  const skills: SkillItem[] = (skillProfile.data?.skills ?? []).map((s: unknown) => {
    if (typeof s === "string") return { name: s, proficiency: null };
    return s as SkillItem;
  });

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <Card elev="raised">
        <div className="mb-4 flex items-center justify-between border-b border-gray-100 pb-4">
          <div>
            <h1 className="text-xl font-bold text-gray-900">{user.full_name}</h1>
            <p className="text-sm text-gray-500">{user.email}</p>
          </div>
          <div className="flex gap-2">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setIsSkillModalOpen(true)}
            >
              Manage Skills
            </Button>
            <Link to="/users">
              <Button variant="secondary" size="sm">
                Back to Users
              </Button>
            </Link>
          </div>
        </div>

        <div className="grid grid-cols-3 gap-4 text-sm pb-4 border-b border-gray-100">
          <div>
            <span className="block text-xs font-medium text-gray-400">Role</span>
            <span className="font-medium text-gray-700">{user.role}</span>
          </div>
          <div>
            <span className="block text-xs font-medium text-gray-400">Team</span>
            <span className="font-medium text-gray-700">{user.team?.name || "—"}</span>
          </div>
          <div>
            <span className="block text-xs font-medium text-gray-400">Status</span>
            <span
              className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${
                user.is_active
                  ? "bg-green-100 text-green-800"
                  : "bg-gray-100 text-gray-800"
              }`}
            >
              {user.is_active ? "Active" : "Inactive"}
            </span>
          </div>
        </div>

        {/* Skills & Bio Profile Details */}
        <div className="mt-4 space-y-4 text-sm">
          <div>
            <h2 className="text-sm font-semibold text-gray-900 mb-2">Skills & Expertise</h2>
            {skills.length === 0 ? (
              <p className="text-xs text-gray-400 italic">No skills listed yet.</p>
            ) : (
              <div className="flex flex-wrap gap-2">
                {skills.map((s) => (
                  <span
                    key={s.name}
                    className="inline-flex items-center gap-1.5 rounded-md bg-blue-50 border border-blue-200 px-2.5 py-1 text-xs text-blue-900"
                  >
                    <span className="font-semibold">{s.name}</span>
                    {s.proficiency && (
                      <span className="text-[10px] text-blue-600 bg-blue-100/60 rounded px-1">
                        {s.proficiency}
                      </span>
                    )}
                  </span>
                ))}
              </div>
            )}
          </div>

          <div>
            <h2 className="text-sm font-semibold text-gray-900 mb-1">Bio</h2>
            {skillProfile.data?.bio ? (
              <p className="text-sm text-gray-600 whitespace-pre-line bg-gray-50 p-3 rounded border border-gray-100">
                {skillProfile.data.bio}
              </p>
            ) : (
              <p className="text-xs text-gray-400 italic">No bio provided.</p>
            )}
          </div>
        </div>
      </Card>

      {/* Activity / Audit History */}
      <Card elev="flat">
        <h2 className="text-sm font-semibold text-gray-900 mb-3">Activity & Audit Trail</h2>
        {historyQuery.isLoading ? (
          <p className="text-xs text-gray-400">Loading activity history…</p>
        ) : (historyQuery.data ?? []).length === 0 ? (
          <p className="text-xs text-gray-400 italic">No profile change history recorded yet.</p>
        ) : (
          <ul className="divide-y divide-gray-100 text-xs">
            {(historyQuery.data ?? []).map((h) => {
              const detail = h.detail as {
                skills_added?: string[];
                skills_removed?: string[];
                skills_updated?: string[];
                bio_changed?: boolean;
              };
              return (
                <li key={h.id} className="py-2.5 space-y-1">
                  <div className="flex justify-between text-gray-500">
                    <span>
                      Changed by <strong className="text-gray-800">{h.actor_name || `User #${h.actor_id}`}</strong>
                    </span>
                    <span>{formatDate(h.created_at)}</span>
                  </div>
                  <div className="text-gray-700 pl-2 border-l-2 border-blue-400">
                    {detail.skills_added && detail.skills_added.length > 0 && (
                      <div>Added: {detail.skills_added.join(", ")}</div>
                    )}
                    {detail.skills_removed && detail.skills_removed.length > 0 && (
                      <div>Removed: {detail.skills_removed.join(", ")}</div>
                    )}
                    {detail.skills_updated && detail.skills_updated.length > 0 && (
                      <div>Updated: {detail.skills_updated.join(", ")}</div>
                    )}
                    {detail.bio_changed && <div>Bio updated</div>}
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </Card>

      {/* Quick-Access Skill Modal */}
      <SkillManagementModal
        open={isSkillModalOpen}
        userId={user.id}
        userName={user.full_name}
        onClose={() => setIsSkillModalOpen(false)}
      />
    </div>
  );
}
