import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent, type KeyboardEvent } from "react";
import { api, errorDetail, type ProficiencyLevel, type SkillItem, type SkillProfile } from "../../api/client";
import { Button } from "../../components/ui/Button";

const EXAMPLE_SKILLS = ["PHP", "Java", ".NET", "QA", "Database"];
const PROFICIENCY_OPTIONS: { label: string; value: ProficiencyLevel | "" }[] = [
  { label: "Unrated", value: "" },
  { label: "Beginner", value: "Beginner" },
  { label: "Intermediate", value: "Intermediate" },
  { label: "Expert", value: "Expert" },
];

/**
 * Self-service Skill Profile Management (feature 007).
 * Any authenticated user can manage their skills, proficiencies, and bio.
 */
export default function SkillProfilePage() {
  const queryClient = useQueryClient();
  const [skills, setSkills] = useState<SkillItem[]>([]);
  const [tagInput, setTagInput] = useState("");
  const [years, setYears] = useState<number>(0);
  const [bio, setBio] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  const profile = useQuery({
    queryKey: ["skill-profile"],
    queryFn: async (): Promise<SkillProfile> => {
      const { data, error, response } = await api.GET("/api/me/skill-profile");
      if (error) throw new Error(await errorDetail(response, error));
      return data as SkillProfile;
    },
    retry: false,
  });

  useEffect(() => {
    if (profile.data) {
      const loadedSkills: SkillItem[] = (profile.data.skills ?? []).map((s: unknown) => {
        if (typeof s === "string") {
          return { name: s, proficiency: null };
        }
        return s as SkillItem;
      });
      setSkills(loadedSkills);
      setYears(profile.data.years_experience ?? 0);
      setBio(profile.data.bio ?? "");
    }
  }, [profile.data]);

  const save = useMutation({
    mutationFn: async () => {
      const { error, response } = await api.PUT("/api/me/skill-profile", {
        body: { skills, years_experience: years, bio },
      });
      if (error) throw new Error(await errorDetail(response, error));
    },
    onSuccess: () => {
      setError(null);
      setSaved(true);
      void queryClient.invalidateQueries({ queryKey: ["skill-profile"] });
      void queryClient.invalidateQueries({ queryKey: ["users"] });
    },
    onError: (e: Error) => {
      setSaved(false);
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

  function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    save.mutate();
  }

  if (profile.isPending) return <p className="text-gray-500">Loading profile…</p>;

  if (profile.isError) {
    return (
      <p role="alert" className="mx-auto max-w-xl text-sm text-red-600">
        {(profile.error as Error).message}
      </p>
    );
  }

  return (
    <form
      onSubmit={submit}
      className="mx-auto max-w-xl space-y-5 rounded-lg bg-white p-6 shadow-sm border border-gray-100"
      aria-label="Skill profile"
    >
      <div>
        <h2 className="text-lg font-semibold text-gray-900">My Skill Profile</h2>
        <p className="text-xs text-gray-500">
          Highlight your competencies, proficiency levels, and background for ticket routing and team matching.
        </p>
      </div>

      <div>
        <label htmlFor="skill-tag-input" className="block text-sm font-medium text-gray-700">
          Skills (press Enter or comma to add)
        </label>
        <div className="mt-1 flex gap-2">
          <input
            id="skill-tag-input"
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
          <div className="mt-3 space-y-2" aria-label="Skill tags">
            {skills.map((s) => (
              <div
                key={s.name}
                className="flex items-center justify-between gap-3 rounded-md bg-gray-50 border border-gray-200 px-3 py-1.5 text-sm"
              >
                <div className="font-medium text-gray-800">{s.name}</div>
                <div className="flex items-center gap-2">
                  <label htmlFor={`prof-${s.name}`} className="sr-only">
                    Proficiency for {s.name}
                  </label>
                  <select
                    id={`prof-${s.name}`}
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
        Years of overall experience
        <input
          type="number"
          min={0}
          max={50}
          value={years}
          onChange={(e) => setYears(Number(e.target.value))}
          className="mt-1 block w-32 rounded border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-hidden"
        />
      </label>

      <label className="block text-sm font-medium text-gray-700">
        Bio
        <textarea
          value={bio}
          onChange={(e) => setBio(e.target.value)}
          maxLength={5000}
          rows={4}
          placeholder="Brief summary of your expertise, systems worked on, and technical background…"
          className="mt-1 block w-full rounded border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-hidden"
        />
        <span className="mt-1 block text-right text-xs text-gray-400">
          {bio.length} / 5000 characters
        </span>
      </label>

      {error && (
        <p role="alert" className="rounded bg-red-50 p-2 text-sm text-red-600">
          {error}
        </p>
      )}
      {saved && !error && (
        <p role="status" className="rounded bg-green-50 p-2 text-sm text-green-700">
          Profile saved.
        </p>
      )}

      <div className="flex justify-end pt-2">
        <Button
          type="submit"
          variant="primary"
          loading={save.isPending}
        >
          Save profile
        </Button>
      </div>
    </form>
  );
}
