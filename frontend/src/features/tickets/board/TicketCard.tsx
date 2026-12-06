import { useDraggable } from "@dnd-kit/core";
import { CircleAlert } from "lucide-react";

import type { Ticket } from "../../../api/client";
import { Badge } from "../../../components/ui/Badge";
import type { BoardVariant } from "./useBoardTickets";

/** Presentational card body shared by the draggable and read-only cards. */
export function TicketCardBody({
  ticket,
  variant,
}: {
  ticket: Ticket;
  variant: BoardVariant;
}) {
  return (
    <div className="rounded-lg border border-gray-200 bg-white p-3 shadow-sm">
      <p className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold text-gray-400">
          #{ticket.id}
        </span>
        <Badge kind="priority" value={ticket.priority} />
      </p>
      <p className="mt-1 line-clamp-2 text-sm font-medium text-gray-900">
        {ticket.description}
      </p>
      <p className="mt-2 flex items-center justify-between gap-2 text-xs text-gray-500">
        <span>
          {variant === "support"
            ? (ticket.assigned_to?.full_name ?? "Unassigned")
            : ticket.created_by.full_name}
        </span>
        {ticket.awaiting_response && (
          <span
            data-testid="awaiting-response-indicator"
            title="Waiting for a reply to an unanswered question"
            className="inline-flex items-center gap-1 font-medium text-amber-600"
          >
            <CircleAlert size={14} aria-hidden />
            <span className="sr-only">Awaiting response</span>
          </span>
        )}
      </p>
    </div>
  );
}

/** Draggable card (Support board only — no drag source exists on the
 * read-only member board, spec FR-005). */
export default function TicketCard({ ticket }: { ticket: Ticket }) {
  const { attributes, listeners, setNodeRef, transform, isDragging } =
    useDraggable({ id: ticket.id });

  return (
    <div
      ref={setNodeRef}
      data-ticket-card={ticket.id}
      data-testid={`ticket-card-${ticket.id}`}
      {...attributes}
      {...listeners}
      className={`cursor-grab touch-none focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 rounded-lg ${
        isDragging ? "opacity-50" : ""
      }`}
      style={
        transform
          ? { transform: `translate3d(${transform.x}px, ${transform.y}px, 0)` }
          : undefined
      }
    >
      <TicketCardBody ticket={ticket} variant="support" />
    </div>
  );
}
