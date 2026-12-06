import { useState, useEffect, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, errorDetail, type Category } from "../../api/client";
import { Modal } from "../../components/ui/Modal";
import { Button } from "../../components/ui/Button";
import { useToast } from "../../components/ui/Toast";

interface CategoryFormModalProps {
  open: boolean;
  onClose: () => void;
  category?: Category | null;
  onSuccess?: () => void;
}

export function CategoryFormModal({
  open,
  onClose,
  category,
  onSuccess,
}: CategoryFormModalProps) {
  const queryClient = useQueryClient();
  const { show } = useToast();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [needsApproval, setNeedsApproval] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      if (category) {
        setName(category.name);
        setDescription(category.description ?? "");
        setNeedsApproval(category.needs_approval);
      } else {
        setName("");
        setDescription("");
        setNeedsApproval(false);
      }
      setError(null);
    }
  }, [open, category]);

  const createCategory = useMutation({
    mutationFn: async () => {
      const { error, response } = await api.POST("/api/categories", {
        body: {
          name,
          description: description || null,
          needs_approval: needsApproval,
        },
      });
      if (error) throw new Error(await errorDetail(response, error));
    },
    onSuccess: () => {
      setError(null);
      show({ kind: "success", message: `Category "${name}" created successfully` });
      void queryClient.invalidateQueries({ queryKey: ["categories"] });
      onSuccess?.();
      onClose();
    },
    onError: (e: Error) => {
      setError(e.message);
    },
  });

  const updateCategory = useMutation({
    mutationFn: async () => {
      if (!category) return;
      const { error, response } = await api.PATCH(
        "/api/categories/{category_id}",
        {
          params: { path: { category_id: category.id } },
          body: {
            name,
            description: description || null,
            needs_approval: needsApproval,
          },
        },
      );
      if (error) throw new Error(await errorDetail(response, error));
    },
    onSuccess: () => {
      setError(null);
      const flagChanged = category && category.needs_approval !== needsApproval;
      const successMsg = flagChanged
        ? `Category "${name}" approval flag ${needsApproval ? "enabled" : "disabled"}`
        : `Category "${name}" updated successfully`;
      show({ kind: "success", message: successMsg });
      void queryClient.invalidateQueries({ queryKey: ["categories"] });
      onSuccess?.();
      onClose();
    },
    onError: (e: Error) => {
      setError(e.message);
    },
  });

  const isPending = createCategory.isPending || updateCategory.isPending;

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (category) {
      updateCategory.mutate();
    } else {
      createCategory.mutate();
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={category ? `Edit category ${category.name}` : "New Category"}
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && (
          <p role="alert" className="rounded bg-red-50 p-2 text-sm text-red-600">
            {error}
          </p>
        )}
        <div>
          <label
            htmlFor="category-name"
            className="block text-sm font-medium text-gray-700"
          >
            Category name
          </label>
          <input
            id="category-name"
            required
            placeholder="Category name (e.g., Bug)"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="mt-1 block w-full rounded border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
          />
        </div>
        <div>
          <label
            htmlFor="category-description"
            className="block text-sm font-medium text-gray-700"
          >
            Description
          </label>
          <input
            id="category-description"
            placeholder="Description (optional)"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            className="mt-1 block w-full rounded border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
          />
        </div>
        <div>
          <label className="flex items-center gap-2 text-sm text-gray-700">
            <input
              type="checkbox"
              aria-label="Needs approval"
              checked={needsApproval}
              onChange={(e) => setNeedsApproval(e.target.checked)}
              className="rounded border-gray-300 text-blue-600 focus:ring-blue-500"
            />
            Needs approval
          </label>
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
            {category ? "Save" : "Create"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
