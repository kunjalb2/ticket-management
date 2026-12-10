import { useEffect, useRef } from "react";
import type { AssistantMessage } from "../../api/client";
import { formatDate } from "../../lib/format";
import { PendingActionCard } from "./PendingActionCard";

/** Example prompts shown when the conversation is empty (feature 014 FR-018). */
const EXAMPLE_PROMPTS = [
  "What is the status of my tickets?",
  "Show my open tickets",
  "Raise a ticket about a VPN login issue",
  "Any unread notifications?",
] as const;

/**
 * Chronological thread (FR-007): user and assistant messages are visually
 * distinct bubbles with timestamps; the full stored thread stays scrollable
 * — nothing is removed as it grows (FR-024) — and the view auto-scrolls to
 * the newest message (feature 014 FR-015).
 */
export function MessageList({
  messages,
  pendingAction,
  onSend,
  onConfirm,
  onCancel,
}: {
  messages: AssistantMessage[];
  pendingAction: AssistantThreadPendingAction | null;
  onSend?: (content: string) => void;
  onConfirm?: () => void;
  onCancel?: () => void;
}) {
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [messages.length, pendingAction]);

  if (messages.length === 0 && pendingAction === null) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center gap-4 p-8 text-center">
        <p className="max-w-md text-sm font-medium text-gray-700">
          Ask about ticket status and details, find tickets, review your
          notifications — or ask me to draft a ticket or comment.
        </p>
        <div className="flex max-w-lg flex-wrap justify-center gap-2">
          {EXAMPLE_PROMPTS.map((prompt) => (
            <button
              key={prompt}
              type="button"
              onClick={() => onSend?.(prompt)}
              className="rounded-full border border-gray-300 bg-white px-3 py-1.5 text-xs text-gray-700 transition-colors hover:border-blue-400 hover:text-blue-700"
            >
              {prompt}
            </button>
          ))}
        </div>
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
              ? "flex max-w-[80%] flex-col items-end self-end rounded-2xl rounded-br-sm bg-blue-600 px-4 py-2 text-sm text-white"
              : "flex max-w-[80%] flex-col items-start self-start rounded-2xl rounded-bl-sm bg-white px-4 py-2 text-sm text-gray-900 shadow"
          }
        >
          <span className="whitespace-pre-wrap">{m.content}</span>
          <time
            dateTime={m.created_at}
            className={
              m.role === "user"
                ? "mt-1 text-[10px] text-blue-200"
                : "mt-1 text-[10px] text-gray-400"
            }
          >
            {formatDate(m.created_at)}
          </time>
        </div>
      ))}
      {pendingAction !== null && (
        <PendingActionCard
          pendingAction={pendingAction}
          onConfirm={onConfirm ?? (() => undefined)}
          onCancel={onCancel ?? (() => undefined)}
        />
      )}
      <div ref={endRef} />
    </div>
  );
}

export type AssistantThreadPendingAction = NonNullable<
  import("../../api/client").AssistantThread["pending_action"]
>;
