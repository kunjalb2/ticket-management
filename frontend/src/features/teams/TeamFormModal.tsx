import { useState, useEffect, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, errorDetail, type Team } from "../../api/client";
import { Modal } from "../../components/ui/Modal";
import { Button } from "../../components/ui/Button";
import { useToast } from "../../components/ui/Toast";

interface TeamFormModalProps {
  open: boolean;
  onClose: () => void;
  team?: Team | null;
  onSuccess?: () => void;
}

export function TeamFormModal({
  open,
  onClose,
  team,
  onSuccess,
}: TeamFormModalProps) {
  const queryClient = useQueryClient();
  const { show } = useToast();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setName(team ? team.name : "");
      setDescription(team?.description ?? "");
      setError(null);
    }
  }, [open, team]);

  const createTeam = useMutation({
    mutationFn: async () => {
      const { error, response } = await api.POST("/api/teams", {
        body: { name, description: description || null },
      });
      if (error) throw new Error(await errorDetail(response, error));
    },
    onSuccess: () => {
      setError(null);
      show({ kind: "success", message: `Team "${name}" created successfully` });
      void queryClient.invalidateQueries({ queryKey: ["teams"] });
      onSuccess?.();
      onClose();
    },
    onError: (e: Error) => {
      setError(e.message);
    },
  });

  const updateTeam = useMutation({
    mutationFn: async () => {
      if (!team) return;
      const { error, response } = await api.PATCH("/api/teams/{team_id}", {
        params: { path: { team_id: team.id } },
        body: { name, description: description || null },
      });
      if (error) throw new Error(await errorDetail(response, error));
    },
    onSuccess: () => {
      setError(null);
      show({ kind: "success", message: `Team "${name}" updated successfully` });
      void queryClient.invalidateQueries({ queryKey: ["teams"] });
      onSuccess?.();
      onClose();
    },
    onError: (e: Error) => {
      setError(e.message);
    },
  });

  const isPending = createTeam.isPending || updateTeam.isPending;

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (team) {
      updateTeam.mutate();
    } else {
      createTeam.mutate();
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={team ? `Edit team ${team.name}` : "New Team"}
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && (
          <p role="alert" className="rounded bg-red-50 p-2 text-sm text-red-600">
            {error}
          </p>
        )}
        <div>
          <label
            htmlFor="team-name"
            className="block text-sm font-medium text-gray-700"
          >
            Team name
          </label>
          <input
            id="team-name"
            required
            placeholder="Team name (e.g., PHP)"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="mt-1 block w-full rounded border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
          />
        </div>
        <div>
          <label
            htmlFor="team-description"
            className="block text-sm font-medium text-gray-700"
          >
            Description
          </label>
          <input
            id="team-description"
            placeholder="Description (optional)"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            className="mt-1 block w-full rounded border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
          />
        </div>
        <div className="flex justify-end gap-2 pt-2">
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
            loading={isPending}
          >
            {team ? "Save" : "Create"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
