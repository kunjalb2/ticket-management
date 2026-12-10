import { useNewAssistantConversation, useAssistantThread, useSendAssistantMessage } from "./useAssistant";
import { MessageList } from "./MessageList";
import { Composer } from "./Composer";

/**
 * Ticket Assistant — full-page routed view at /assistant (Principle VIII,
 * clarify 2026-12-10 Q2). Every signed-in role; refresh-safe server-stored
 * thread (FR-006/FR-008). Working indicator from the send mutation
 * (FR-007, no streaming) as a polite live region. Rate-limit and
 * unavailable errors surface inline (FR-019/FR-022). The pending-action
 * card's Confirm/Cancel send the deterministic "confirm"/"cancel"
 * messages (feature 014 FR-017) — identical server effect to typing them.
 */
export default function AssistantPage() {
  const thread = useAssistantThread();
  const send = useSendAssistantMessage();
  const newConversation = useNewAssistantConversation();

  const messages = thread.data?.messages ?? [];
  const busy = send.isPending || newConversation.isPending;

  const deliver = (content: string) => {
    if (!busy) send.mutate(content);
  };

  return (
    <div className="flex h-[calc(100vh-3.5rem)] flex-col">
      <div className="flex items-center justify-between border-b bg-white px-6 py-3">
        <div>
          <h1 className="text-lg font-semibold text-gray-900">Ticket Assistant</h1>
          <p className="text-xs text-gray-500">
            Check tickets, find tickets, review notifications — or draft one.
          </p>
        </div>
        <button
          type="button"
          onClick={() => newConversation.mutate()}
          disabled={busy}
          className="rounded-lg border border-gray-300 px-3 py-1.5 text-sm text-gray-700 transition-colors hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-50"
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
          onSend={deliver}
          onConfirm={() => deliver("confirm")}
          onCancel={() => deliver("cancel")}
        />
      )}

      {send.isPending && (
        <p
          className="flex items-center gap-2 px-4 pb-1 text-xs text-gray-500"
          aria-live="polite"
        >
          <span className="inline-flex gap-1" aria-hidden="true">
            <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-gray-400 [animation-delay:-0.3s]" />
            <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-gray-400 [animation-delay:-0.15s]" />
            <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-gray-400" />
          </span>
          Thinking…
        </p>
      )}

      <Composer
        onSend={deliver}
        disabled={busy}
        error={send.isError ? send.error.message : null}
      />
    </div>
  );
}
