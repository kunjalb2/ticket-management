import { useState, type FormEvent } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, type TicketPriority } from "../../api/client";
import { useCreateTicket } from "./hooks";
import { useTriageSuggestion } from "./useTriageSuggestion";
import {
  TriageSuggestionStrip,
  type TriageSuggestionParts,
} from "./TriageSuggestionStrip";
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

/**
 * Strip lifecycle for the audit context (feature 015, US3): `shown` when a
 * suggestion is on screen, `dismissed` after Dismiss, `never` if the user
 * never requested one. Only a shown strip can ever attach audit context to
 * the create payload — a dismissed or never-requested strip leaves no trace.
 */
type StripState = "shown" | "dismissed" | "never";

export default function NewTicketPage() {
  const navigate = useNavigate();
  const createTicket = useCreateTicket();
  const categories = useActiveCategories();
  const { show } = useToast();
  const triage = useTriageSuggestion();

  const [categoryId, setCategoryId] = useState("");
  const [description, setDescription] = useState("");
  const [priority, setPriority] = useState<TicketPriority>("medium");
  const [error, setError] = useState<string | null>(null);
  const [stripState, setStripState] = useState<StripState>("never");
  const [applied, setApplied] = useState(false);

  function handleRequestSuggestion() {
    // Explicit user action only (FR-001) — no auto-request while typing.
    setStripState("shown");
    setApplied(false);
    triage.request(description);
  }

  function handleApply(parts: TriageSuggestionParts) {
    // Apply only pre-fills form fields (FR-004); everything stays editable
    // (FR-005) — the normal creation flow runs unchanged.
    if (parts.category) setCategoryId(String(parts.category.id));
    if (parts.priority) setPriority(parts.priority);
    setApplied(true);
  }

  function handleDismiss() {
    // Dismiss leaves the form untouched (FR-006) and clears pending state.
    setStripState("dismissed");
    setApplied(false);
    triage.reset();
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!categoryId) {
      setError("Pick a category");
      return;
    }
    setError(null);
    // Audit context (US3, research D5/D6): attached ONLY when a suggestion
    // strip was shown at submit time — dismissed or never-requested strips
    // leave no trace. `applied` records whether the user clicked Apply;
    // the server reads the FINAL values from the created ticket itself.
    const shown = triage.suggestion;
    const triageContext =
      stripState === "shown" && shown?.status === "suggestion"
        ? {
            applied,
            category_id: shown.category?.id ?? null,
            category_name: shown.category?.name ?? null,
            priority: shown.priority ?? null,
            summary: shown.summary ?? null,
            rationale: shown.rationale ?? null,
          }
        : undefined;
    // FR-013: a response arriving after submit is discarded entirely.
    triage.reset();
    createTicket.mutate(
      {
        category_id: Number(categoryId),
        description,
        priority,
        ...(triageContext ? { triage_suggestion: triageContext } : {}),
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

      <TriageSuggestionStrip
        result={triage.suggestion}
        loading={triage.isLoading}
        onApply={handleApply}
        onDismiss={handleDismiss}
      />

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

        <div className="flex items-center justify-between pt-4">
          <button
            type="button"
            data-testid="suggest-fields"
            onClick={handleRequestSuggestion}
            disabled={!description.trim() || triage.isLoading}
            className="rounded border border-indigo-300 bg-indigo-50 px-4 py-2 text-sm font-medium text-indigo-700 shadow-sm hover:bg-indigo-100 disabled:opacity-50"
          >
            {triage.isLoading ? "Suggesting…" : "Suggest fields"}
          </button>
          <div className="flex gap-3">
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
        </div>
      </form>
    </div>
  );
}
