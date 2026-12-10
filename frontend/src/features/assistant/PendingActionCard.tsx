import type { AssistantThreadPendingAction } from "./MessageList";
import { useActiveCategories } from "./useAssistant";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";

/**
 * Renders the EXACT draft awaiting confirmation (FR-014) as a prominent,
 * self-contained card (feature 014 FR-017): every field of the proposed
 * write is listed, with one-click Confirm/Cancel that send the
 * deterministic "confirm"/"cancel" messages — identical server effect to
 * typing them. The category NAME is display-only (resolved from the
 * categories query; the stored payload keeps the category_id).
 */
export function PendingActionCard({
  pendingAction,
  onConfirm,
  onCancel,
}: {
  pendingAction: AssistantThreadPendingAction;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const { kind, payload } = pendingAction;
  const categories = useActiveCategories();

  const categoryName =
    kind === "create_ticket"
      ? (categories.data ?? []).find((c) => c.id === payload.category_id)
          ?.name ?? `Category #${payload.category_id}`
      : null;

  return (
    <div
      data-testid="pending-action-card"
      className="self-start w-full max-w-[85%] rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-gray-900 shadow-sm"
    >
      <p className="mb-2 font-semibold text-amber-800">
        {kind === "create_ticket"
          ? "Draft ticket — confirm to create:"
          : "Draft comment — confirm to post:"}
      </p>

      <dl className="space-y-2">
        {kind === "create_ticket" ? (
          <>
            <div>
              <dt className="text-xs font-medium uppercase tracking-wide text-gray-500">
                Description
              </dt>
              <dd className="whitespace-pre-wrap">{payload.description}</dd>
            </div>
            <div className="flex items-center gap-6">
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide text-gray-500">
                  Category
                </dt>
                <dd>{categoryName}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium uppercase tracking-wide text-gray-500">
                  Priority
                </dt>
                <dd>
                  <Badge kind="priority" value={payload.priority} />
                </dd>
              </div>
            </div>
          </>
        ) : (
          <>
            <div>
              <dt className="text-xs font-medium uppercase tracking-wide text-gray-500">
                Ticket
              </dt>
              <dd>Ticket #{payload.ticket_id}</dd>
            </div>
            <div>
              <dt className="text-xs font-medium uppercase tracking-wide text-gray-500">
                Comment
              </dt>
              <dd className="whitespace-pre-wrap">{payload.body}</dd>
            </div>
            {payload.is_question && (
              <dd className="text-xs font-medium text-blue-700">
                Marked as a question
              </dd>
            )}
          </>
        )}
      </dl>

      <div className="mt-3 flex items-center gap-2">
        <Button variant="primary" size="sm" onClick={onConfirm}>
          Confirm
        </Button>
        <Button variant="secondary" size="sm" onClick={onCancel}>
          Cancel
        </Button>
        <span className="text-xs text-gray-500">
          …or just reply with what to change.
        </span>
      </div>
    </div>
  );
}
