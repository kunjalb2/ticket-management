import { useNewAssistantConversation, useAssistantThread, useSendAssistantMessage } from "./useAssistant";
import { MessageList } from "./MessageList";
import { Composer } from "./Composer";

/**
 * Ticket Assistant — full-page routed view at /assistant (Principle VIII,
 * clarify 2026-12-10 Q2). Every signed-in role; refresh-safe server-stored
 * thread (FR-006/FR-008). Working indicator from the send mutation
 * (FR-007, no streaming). Rate-limit and unavailable errors surface inline
 * (FR-019/FR-022).
 */
export default function AssistantPage() {
  const thread = useAssistantThread();
  const send = useSendAssistantMessage();
  const newConversation = useNewAssistantConversation();

  const messages = thread.data?.messages ?? [];
  const busy = send.isPending || newConversation.isPending;

  return (
    <div className="flex h-[calc(100vh-3.5rem)] flex-col">
      <div className="flex items-center justify-between border-b bg-white px-6 py-3">
        <h1 className="text-lg font-semibold text-gray-900">Ticket Assistant</h1>
        <button
          type="button"
          onClick={() => newConversation.mutate()}
          disabled={busy}
          className="rounded-lg border border-gray-300 px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-50 disabled:opacity-50"
        >
          New conversation
        </button>
      </div>

      {thread.isLoading ? (
        <div className="flex flex-1 items-center justify-center text-sm text-gray-500">
          Loading conversation…
        </div>
      ) : (
        <MessageList
          messages={messages}
          pendingAction={thread.data?.pending_action ?? null}
        />
      )}

      {send.isPending && (
        <p className="px-4 pb-1 text-xs text-gray-500" aria-live="polite">
          Thinking…
        </p>
      )}

      <Composer
        onSend={(content) => send.mutate(content)}
        disabled={busy}
        error={send.isError ? send.error.message : null}
      />
    </div>
  );
}
