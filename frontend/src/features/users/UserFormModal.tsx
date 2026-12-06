import { useState, useEffect, type FormEvent, type KeyboardEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  api,
  errorDetail,
  type ProficiencyLevel,
  type Role,
  type SkillItem,
  type SkillProfile,
  type Team,
  type UserPublic,
} from "../../api/client";
import { Modal } from "../../components/ui/Modal";
import { Button } from "../../components/ui/Button";
import { useToast } from "../../components/ui/Toast";

const ROLES: Role[] = ["super_admin", "team_leader", "team_member"];
const PROFICIENCY_OPTIONS: { label: string; value: ProficiencyLevel | "" }[] = [
  { label: "Unrated", value: "" },
  { label: "Beginner", value: "Beginner" },
  { label: "Intermediate", value: "Intermediate" },
  { label: "Expert", value: "Expert" },
];

interface UserFormModalProps {
  open: boolean;
  onClose: () => void;
  user?: UserPublic | null;
  onSuccess?: () => void;
}

export function UserFormModal({
  open,
  onClose,
  user,
  onSuccess,
}: UserFormModalProps) {
  const queryClient = useQueryClient();
  const { show } = useToast();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<Role>("team_member");
  const [teamId, setTeamId] = useState("");
  const [skills, setSkills] = useState<SkillItem[]>([]);
  const [tagInput, setTagInput] = useState("");
  const [bio, setBio] = useState("");
  const [error, setError] = useState<string | null>(null);

  const teams = useQuery({
    queryKey: ["teams"],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/teams");
      if (error) return [];
      return (data ?? []) as Team[];
    },
    enabled: open,
  });

  const profileQuery = useQuery({
    queryKey: ["skill-profile", user?.id],
    queryFn: async (): Promise<SkillProfile> => {
      const res = await api.GET?.(
        "/api/users/{user_id}/skill-profile",
        { params: { path: { user_id: user!.id } } }
      );
      if (res?.error) throw new Error(await errorDetail(res.response, res.error));
      return (res?.data ?? { user_id: user!.id, skills: [], years_experience: 0, bio: null }) as SkillProfile;
    },
    enabled: open && Boolean(user?.id),
    retry: false,
  });

  useEffect(() => {
    if (open) {
      if (user) {
        setFullName(user.full_name);
        setEmail(user.email);
        setPassword("");
        setRole(user.role);
        setTeamId(user.team?.id ? String(user.team.id) : "");
      } else {
        setFullName("");
        setEmail("");
        setPassword("");
        setRole("team_member");
        setTeamId("");
        setSkills([]);
        setBio("");
      }
      setTagInput("");
      setError(null);
    }
  }, [open, user]);

  useEffect(() => {
    if (open && user && profileQuery.data) {
      const loaded: SkillItem[] = (profileQuery.data.skills ?? []).map((s: unknown) => {
        if (typeof s === "string") return { name: s, proficiency: null };
        return s as SkillItem;
      });
      setSkills(loaded);
      setBio(profileQuery.data.bio ?? "");
    }
  }, [open, user, profileQuery.data]);

  const createOrUpdate = useMutation({
    mutationFn: async () => {
      const parsedTeamId =
        role === "super_admin" ? null : Number(teamId) || null;

      if (!user) {
        const { error, response } = await api.POST("/api/users", {
          body: {
            full_name: fullName,
            email,
            password,
            role,
            team_id: parsedTeamId,
          },
        });
        if (error) throw new Error(await errorDetail(response, error));
      } else {
        const { error, response } = await api.PATCH("/api/users/{user_id}", {
          params: { path: { user_id: user.id } },
          body: {
            full_name: fullName,
            email,
            role,
            team_id: parsedTeamId,
          },
        });
        if (error) throw new Error(await errorDetail(response, error));

        // Also update skill profile if editing existing user
        if (typeof api.PUT === "function") {
          const res = await api.PUT(
            "/api/users/{user_id}/skill-profile",
            {
              params: { path: { user_id: user.id } },
              body: {
                skills,
                years_experience: profileQuery.data?.years_experience ?? 0,
                bio,
              },
            }
          );
          if (res?.error) throw new Error(await errorDetail(res.response, res.error));
        }
      }
    },
    onSuccess: () => {
      setError(null);
      const isEdit = Boolean(user);
      const isRoleChange = Boolean(user && user.role !== role);
      let successMsg = isEdit
        ? `User "${fullName}" updated successfully`
        : `User "${fullName}" created successfully`;
      if (isRoleChange) {
        successMsg = `User "${fullName}" role changed to ${role}`;
      }
      show({ kind: "success", message: successMsg });
      void queryClient.invalidateQueries({ queryKey: ["users"] });
      void queryClient.invalidateQueries({ queryKey: ["teams"] });
      if (user?.id) {
        void queryClient.invalidateQueries({ queryKey: ["skill-profile", user.id] });
      }
      onSuccess?.();
      onClose();
    },
    onError: (e: Error) => {
      setError(e.message);
    },
  });

  const needsTeam = role !== "super_admin";

  function addSkillTag(tag: string) {
    const t = tag.trim();
    if (!t) return;
    if (skills.some((s) => s.name.toLowerCase() === t.toLowerCase())) {
      setError(`Duplicate skill tag: '${t}' is already added`);
      return;
    }
    setError(null);
    setSkills([...skills, { name: t, proficiency: null }]);
    setTagInput("");
  }

  function removeSkillTag(name: string) {
    setSkills(skills.filter((s) => s.name !== name));
  }

  function setSkillProficiency(name: string, prof: ProficiencyLevel | "") {
    setSkills(
      skills.map((s) =>
        s.name === name ? { ...s, proficiency: prof ? prof : null } : s
      )
    );
  }

  function onSkillKeyDown(e: KeyboardEvent<HTMLInputElement>) {
    if (e.key === "Enter" || e.key === ",") {
      e.preventDefault();
      addSkillTag(tagInput);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    createOrUpdate.mutate();
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={user ? `Edit user ${user.full_name}` : "New User"}
      maxWidth="max-w-lg"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && (
          <p role="alert" className="rounded bg-red-50 p-2 text-sm text-red-600">
            {error}
          </p>
        )}
        <div>
          <label
            htmlFor="user-fullname"
            className="block text-sm font-medium text-gray-700"
          >
            Full name
          </label>
          <input
            id="user-fullname"
            required
            placeholder="Full name"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            className="mt-1 block w-full rounded border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
          />
        </div>
        <div>
          <label
            htmlFor="user-email"
            className="block text-sm font-medium text-gray-700"
          >
            Email
          </label>
          <input
            id="user-email"
            required
            type="email"
            placeholder="Email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="mt-1 block w-full rounded border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
          />
        </div>
        {!user && (
          <div>
            <label
              htmlFor="user-password"
              className="block text-sm font-medium text-gray-700"
            >
              Password
            </label>
            <input
              id="user-password"
              required
              type="password"
              placeholder="Password (min 10 chars)"
              minLength={10}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1 block w-full rounded border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
            />
          </div>
        )}
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label
              htmlFor="user-role"
              className="block text-sm font-medium text-gray-700"
            >
              Role
            </label>
            <select
              id="user-role"
              aria-label="Role"
              value={role}
              onChange={(e) => setRole(e.target.value as Role)}
              className="mt-1 block w-full rounded border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
            >
              {ROLES.map((r) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label
              htmlFor="user-team"
              className="block text-sm font-medium text-gray-700"
            >
              Team
            </label>
            <select
              id="user-team"
              aria-label="Team"
              value={teamId}
              onChange={(e) => setTeamId(e.target.value)}
              disabled={!needsTeam}
              required={needsTeam}
              className="mt-1 block w-full rounded border border-gray-300 px-3 py-2 text-sm disabled:bg-gray-100 focus:border-blue-500 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
            >
              <option value="">Choose team…</option>
              {teams.data?.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Dedicated Skills & Bio Section when editing a user */}
        {user && (
          <div className="border-t border-gray-200 pt-4 space-y-3">
            <h3 className="text-sm font-semibold text-gray-900">Skills & Bio</h3>
            <div>
              <label htmlFor="user-skills-input" className="block text-xs font-medium text-gray-600">
                Skills (press Enter or comma to add)
              </label>
              <div className="mt-1 flex gap-2">
                <input
                  id="user-skills-input"
                  value={tagInput}
                  onChange={(e) => setTagInput(e.target.value)}
                  onKeyDown={onSkillKeyDown}
                  placeholder="e.g., Python"
                  className="w-full rounded border border-gray-300 px-3 py-1.5 text-xs focus:border-blue-500 focus:outline-hidden"
                />
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={() => addSkillTag(tagInput)}
                >
                  Add
                </Button>
              </div>
            </div>

            {skills.length > 0 && (
              <div className="max-h-36 overflow-y-auto space-y-1.5 pr-1">
                {skills.map((s) => (
                  <div
                    key={s.name}
                    className="flex items-center justify-between gap-2 rounded bg-gray-50 border border-gray-200 px-2.5 py-1 text-xs"
                  >
                    <span className="font-medium text-gray-800">{s.name}</span>
                    <div className="flex items-center gap-1.5">
                      <select
                        aria-label={`Proficiency for ${s.name}`}
                        value={s.proficiency ?? ""}
                        onChange={(e) =>
                          setSkillProficiency(s.name, e.target.value as ProficiencyLevel | "")
                        }
                        className="rounded border border-gray-300 bg-white px-1.5 py-0.5 text-xs"
                      >
                        {PROFICIENCY_OPTIONS.map((opt) => (
                          <option key={opt.value} value={opt.value}>
                            {opt.label}
                          </option>
                        ))}
                      </select>
                      <button
                        type="button"
                        aria-label={`Remove skill ${s.name}`}
                        onClick={() => removeSkillTag(s.name)}
                        className="text-gray-400 hover:text-red-600 font-bold px-1"
                      >
                        ×
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}

            <div>
              <label htmlFor="user-bio-input" className="block text-xs font-medium text-gray-600">
                Bio
              </label>
              <textarea
                id="user-bio-input"
                value={bio}
                onChange={(e) => setBio(e.target.value)}
                maxLength={5000}
                rows={2}
                placeholder="User bio..."
                className="mt-1 block w-full rounded border border-gray-300 px-2.5 py-1.5 text-xs focus:border-blue-500 focus:outline-hidden"
              />
            </div>
          </div>
        )}

        <div className="flex justify-end gap-2 pt-2 border-t border-gray-100">
          <Button
            type="button"
            variant="secondary"
            onClick={onClose}
          >
            Cancel
          </Button>
          <Button
            type="submit"
            variant="primary"
            loading={createOrUpdate.isPending}
          >
            {user ? "Save" : "Create"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
