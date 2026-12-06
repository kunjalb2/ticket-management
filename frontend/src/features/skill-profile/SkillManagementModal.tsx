import { useState, useEffect, type FormEvent, type KeyboardEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, errorDetail, type ProficiencyLevel, type SkillItem, type SkillProfile } from "../../api/client";
import { Modal } from "../../components/ui/Modal";
import { Button } from "../../components/ui/Button";
import { useToast } from "../../components/ui/Toast";

const EXAMPLE_SKILLS = ["PHP", "Java", ".NET", "QA", "Database"];
const PROFICIENCY_OPTIONS: { label: string; value: ProficiencyLevel | "" }[] = [
  { label: "Unrated", value: "" },
  { label: "Beginner", value: "Beginner" },
  { label: "Intermediate", value: "Intermediate" },
  { label: "Expert", value: "Expert" },
];

interface SkillManagementModalProps {
  open: boolean;
  onClose: () => void;
  userId: number;
  userName: string;
  onSuccess?: () => void;
}

export function SkillManagementModal({
  open,
  onClose,
  userId,
  userName,
  onSuccess,
}: SkillManagementModalProps) {
  const queryClient = useQueryClient();
  const { show } = useToast();
  const [skills, setSkills] = useState<SkillItem[]>([]);
  const [tagInput, setTagInput] = useState("");
  const [years, setYears] = useState<number>(0);
  const [bio, setBio] = useState("");
  const [error, setError] = useState<string | null>(null);

  const profile = useQuery({
    queryKey: ["skill-profile", userId],
    queryFn: async (): Promise<SkillProfile> => {
      const { data, error, response } = await api.GET("/api/users/{user_id}/skill-profile", {
        params: { path: { user_id: userId } },
      });
      if (error) throw new Error(await errorDetail(response, error));
      return data as SkillProfile;
    },
    enabled: open && !isNaN(userId),
    retry: false,
  });

  useEffect(() => {
    if (open && profile.data) {
      const loadedSkills: SkillItem[] = (profile.data.skills ?? []).map((s: unknown) => {
        if (typeof s === "string") {
          return { name: s, proficiency: null };
        }
        return s as SkillItem;
      });
      setSkills(loadedSkills);
      setYears(profile.data.years_experience ?? 0);
      setBio(profile.data.bio ?? "");
      setError(null);
    } else if (open && !profile.isLoading && !profile.data) {
      setSkills([]);
      setYears(0);
      setBio("");
      setError(null);
    }
  }, [open, profile.data, profile.isLoading]);

  const save = useMutation({
    mutationFn: async () => {
      const { error, response } = await api.PUT("/api/users/{user_id}/skill-profile", {
        params: { path: { user_id: userId } },
        body: { skills, years_experience: years, bio },
      });
      if (error) throw new Error(await errorDetail(response, error));
    },
    onSuccess: () => {
      setError(null);
      show({
        kind: "success",
        message: `Skills updated for "${userName}"`,
      });
      void queryClient.invalidateQueries({ queryKey: ["users"] });
      void queryClient.invalidateQueries({ queryKey: ["roster"] });
      void queryClient.invalidateQueries({ queryKey: ["teams"] });
      void queryClient.invalidateQueries({ queryKey: ["skill-profile", userId] });
      onSuccess?.();
      onClose();
    },
    onError: (e: Error) => {
      setError(e.message);
    },
  });

  function addTag(tag: string) {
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

  function removeTag(name: string) {
    setSkills(skills.filter((s) => s.name !== name));
  }

  function setSkillProficiency(name: string, prof: ProficiencyLevel | "") {
    setSkills(
      skills.map((s) =>
        s.name === name ? { ...s, proficiency: prof ? prof : null } : s
      )
    );
  }

  function onTagKeyDown(e: KeyboardEvent<HTMLInputElement>) {
    if (e.key === "Enter" || e.key === ",") {
      e.preventDefault();
      addTag(tagInput);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    save.mutate();
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={`Manage Skills: ${userName}`}
      maxWidth="max-w-lg"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && (
          <p role="alert" className="rounded bg-red-50 p-2 text-sm text-red-600">
            {error}
          </p>
        )}

        <div>
          <label htmlFor="modal-tag-input" className="block text-sm font-medium text-gray-700">
            Skills (press Enter or comma to add)
          </label>
          <div className="mt-1 flex gap-2">
            <input
              id="modal-tag-input"
              value={tagInput}
              onChange={(e) => setTagInput(e.target.value)}
              onKeyDown={onTagKeyDown}
              placeholder="e.g., Database"
              className="w-full rounded border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
            />
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => addTag(tagInput)}
            >
              Add
            </Button>
          </div>
          <div className="mt-1 text-xs text-gray-400">
            Suggestions: {EXAMPLE_SKILLS.join(", ")}
          </div>

          {skills.length > 0 && (
            <div className="mt-3 max-h-48 overflow-y-auto space-y-2 pr-1" aria-label="Skill tags">
              {skills.map((s) => (
                <div
                  key={s.name}
                  className="flex items-center justify-between gap-3 rounded-md bg-gray-50 border border-gray-200 px-3 py-1.5 text-sm"
                >
                  <div className="font-medium text-gray-800">{s.name}</div>
                  <div className="flex items-center gap-2">
                    <label htmlFor={`modal-prof-${s.name}`} className="sr-only">
                      Proficiency for {s.name}
                    </label>
                    <select
                      id={`modal-prof-${s.name}`}
                      aria-label={`Proficiency for ${s.name}`}
                      value={s.proficiency ?? ""}
                      onChange={(e) =>
                        setSkillProficiency(s.name, e.target.value as ProficiencyLevel | "")
                      }
                      className="rounded border border-gray-300 bg-white px-2 py-1 text-xs focus:border-blue-500 focus:outline-hidden"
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
                      onClick={() => removeTag(s.name)}
                      className="text-gray-400 hover:text-red-600 font-bold px-1 text-base leading-none"
                    >
                      ×
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <label className="block text-sm font-medium text-gray-700">
          Years of experience
          <input
            type="number"
            min={0}
            max={50}
            value={years}
            onChange={(e) => setYears(Number(e.target.value))}
            className="mt-1 block w-28 rounded border border-gray-300 px-3 py-1.5 text-sm focus:border-blue-500 focus:outline-hidden"
          />
        </label>

        <label className="block text-sm font-medium text-gray-700">
          Bio
          <textarea
            value={bio}
            onChange={(e) => setBio(e.target.value)}
            maxLength={5000}
            rows={3}
            placeholder="User biography, system expertise, or certifications…"
            className="mt-1 block w-full rounded border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-hidden"
          />
          <span className="mt-0.5 block text-right text-xs text-gray-400">
            {bio.length} / 5000 characters
          </span>
        </label>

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
            loading={save.isPending}
          >
            Save
          </Button>
        </div>
      </form>
    </Modal>
  );
}
