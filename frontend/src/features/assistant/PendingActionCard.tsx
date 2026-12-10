import type { AssistantThreadPendingAction } from "./MessageList";

/**
 * Renders the EXACT draft awaiting confirmation (FR-014) — the structured
 * `pending_action` object from the API, never a re-phrase.
 */
export function PendingActionCard({
  pendingAction,
}: {
  pendingAction: AssistantThreadPendingAction;
}) {
  const { kind, payload } = pendingAction;
  return (
    <div
      data-testid="pending-action-card"
      className="self-start max-w-[85%] rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm text-gray-900"
    >
      <p className="mb-1 font-medium text-amber-800">
        {kind === "create_ticket" ? "Draft ticket — confirm to create:" : "Draft comment — confirm to post:"}
      </p>
      {kind === "create_ticket" ? (
        <p className="whitespace-pre-wrap">{payload.description}</p>
      ) : (
        <>
          <p className="text-gray-500">Ticket #{payload.ticket_id}</p>
          <p className="whitespace-pre-wrap">{payload.body}</p>
          {payload.is_question && (
            <p className="mt-1 text-xs font-medium text-blue-700">Marked as a question</p>
          )}
        </>
      )}
      <p className="mt-2 text-xs text-gray-500">
        Reply “yes” to confirm, or just tell me what to change.
      </p>
    </div>
  );
}
