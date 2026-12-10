import type { AssistantMessage } from "../../api/client";
import { PendingActionCard } from "./PendingActionCard";

/**
 * Chronological thread (FR-007): user and assistant messages are visually
 * distinct; the full stored thread stays scrollable — nothing is removed
 * as it grows (FR-024).
 */
export function MessageList({
  messages,
  pendingAction,
}: {
  messages: AssistantMessage[];
  pendingAction: AssistantThreadPendingAction | null;
}) {
  if (messages.length === 0 && pendingAction === null) {
    return (
      <div className="flex flex-1 items-center justify-center text-sm text-gray-500">
        Ask about ticket status, find tickets, review notifications — or ask
        me to draft a ticket or comment.
      </div>
    );
  }
  return (
    <div className="flex flex-1 flex-col gap-3 overflow-y-auto p-4">
      {messages.map((m) => (
        <div
          key={m.id}
          data-testid="assistant-message"
          className={
            m.role === "user"
              ? "self-end max-w-[80%] rounded-2xl rounded-br-sm bg-blue-600 px-4 py-2 text-sm text-white"
              : "self-start max-w-[80%] rounded-2xl rounded-bl-sm bg-white px-4 py-2 text-sm text-gray-900 shadow"
          }
        >
          {m.content}
        </div>
      ))}
      {pendingAction !== null && <PendingActionCard pendingAction={pendingAction} />}
    </div>
  );
}

export type AssistantThreadPendingAction = NonNullable<
  import("../../api/client").AssistantThread["pending_action"]
>;
