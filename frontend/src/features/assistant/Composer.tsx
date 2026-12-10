import { useState, type FormEvent } from "react";

/**
 * Message composer (FR-007/FR-022/FR-019): disabled while a send is in
 * flight (working indicator lives in the page), and inline error surface
 * for rate-limit (429) and unavailable (503) responses.
 */
export function Composer({
  onSend,
  disabled,
  error,
}: {
  onSend: (content: string) => void;
  disabled: boolean;
  error: string | null;
}) {
  const [value, setValue] = useState("");

  function submit(event: FormEvent) {
    event.preventDefault();
    const trimmed = value.trim();
    if (!trimmed || disabled) return;
    onSend(trimmed);
    setValue("");
  }

  return (
    <form onSubmit={submit} className="border-t bg-white p-3">
      {error !== null && (
        <p role="alert" className="mb-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </p>
      )}
      <div className="flex gap-2">
        <input
          type="text"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          placeholder="Ask about tickets, or ask me to draft one…"
          aria-label="Message the Ticket Assistant"
          disabled={disabled}
          className="flex-1 rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none disabled:bg-gray-100"
        />
        <button
          type="submit"
          disabled={disabled || value.trim() === ""}
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          Send
        </button>
      </div>
    </form>
  );
}
