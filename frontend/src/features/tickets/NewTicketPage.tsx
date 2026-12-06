import { useState, type FormEvent } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, type TicketPriority } from "../../api/client";
import { useCreateTicket } from "./hooks";
import { useToast } from "../../components/ui/Toast";

const PRIORITIES: TicketPriority[] = ["low", "medium", "high", "critical"];

function useActiveCategories() {
  return useQuery({
    queryKey: ["categories", "active"],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/categories");
      if (error) throw new Error("Failed to load categories");
      return (data ?? []).filter((c) => c.is_active);
    },
  });
}

export default function NewTicketPage() {
  const navigate = useNavigate();
  const createTicket = useCreateTicket();
  const categories = useActiveCategories();
  const { show } = useToast();

  const [categoryId, setCategoryId] = useState("");
  const [description, setDescription] = useState("");
  const [priority, setPriority] = useState<TicketPriority>("medium");
  const [error, setError] = useState<string | null>(null);

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!categoryId) {
      setError("Pick a category");
      return;
    }
    setError(null);
    createTicket.mutate(
      {
        category_id: Number(categoryId),
        description,
        priority,
      },
      {
        onSuccess: (data: any) => {
          const newId = data?.id;
          show({
            kind: "success",
            message: newId ? `Ticket #${newId} created successfully` : "Ticket created successfully",
          });
          if (newId) {
            navigate(`/tickets/${newId}`);
          } else {
            navigate("/tickets");
          }
        },
        onError: (err) => {
          show({ kind: "error", message: err.message });
          setError(err.message);
        },
      },
    );
  }

  return (
    <div className="mx-auto max-w-2xl rounded-lg bg-white p-6 shadow">
      <div className="mb-6 flex items-center justify-between border-b pb-4">
        <h1 className="text-xl font-bold text-gray-900">Create New Ticket</h1>
        <Link
          to="/tickets"
          className="text-sm text-gray-500 hover:text-gray-700"
        >
          Cancel
        </Link>
      </div>

      {error && (
        <div className="mb-4 rounded bg-red-50 p-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label
            htmlFor="ticket-category"
            className="block text-sm font-medium text-gray-700"
          >
            Category
          </label>
          <select
            id="ticket-category"
            aria-label="Category"
            value={categoryId}
            onChange={(e) => setCategoryId(e.target.value)}
            className="mt-1 block w-full rounded border border-gray-300 p-2 text-sm shadow-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
          >
            <option value="">Select a category</option>
            {(categories.data ?? []).map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} {c.needs_approval ? "(Requires Approval)" : ""}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label
            htmlFor="ticket-priority"
            className="block text-sm font-medium text-gray-700"
          >
            Priority
          </label>
          <select
            id="ticket-priority"
            aria-label="Priority"
            value={priority}
            onChange={(e) => setPriority(e.target.value as TicketPriority)}
            className="mt-1 block w-full rounded border border-gray-300 p-2 text-sm shadow-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
          >
            {PRIORITIES.map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label
            htmlFor="ticket-description"
            className="block text-sm font-medium text-gray-700"
          >
            Description
          </label>
          <textarea
            id="ticket-description"
            aria-label="Description"
            rows={4}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Describe the issue..."
            className="mt-1 block w-full rounded border border-gray-300 p-2 text-sm shadow-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
          />
        </div>

        <div className="flex justify-end gap-3 pt-4">
          <button
            type="button"
            onClick={() => navigate("/tickets")}
            className="rounded border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 shadow-sm hover:bg-gray-50"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={createTicket.isPending}
            className="rounded bg-blue-600 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-blue-700 disabled:opacity-50"
          >
            {createTicket.isPending ? "Creating…" : "Create Ticket"}
          </button>
        </div>
      </form>
    </div>
  );
}
