import { useDroppable } from "@dnd-kit/core";
import { Inbox } from "lucide-react";
import type { ReactNode } from "react";

import type { Ticket } from "../../../api/client";
import { EmptyState } from "../../../components/ui/EmptyState";
import { STATUS_LABELS } from "./boardRules";

interface BoardColumnProps {
  status: string;
  tickets: Ticket[];
  /** True while a card whose ALLOWED_TARGETS excludes this column is being
   * dragged — renders the disabled/rejected drop affordance (FR-009) and
   * refuses the drop. */
  disallowed?: boolean;
  /** Card renderer — draggable (support) or clickable read-only (member). */
  renderCard: (ticket: Ticket) => ReactNode;
}

/**
 * One board column (FR-017/FR-020): status label + card count in the
 * header, EmptyState when empty, fixed width inside a horizontally
 * scrolling row (FR-018 — columns never stack). Droppable only in the
 * support variant via `droppableId`.
 */
export default function BoardColumn({
  status,
  tickets,
  disallowed = false,
  renderCard,
  droppableId,
}: BoardColumnProps & { droppableId?: string }) {
  const droppable = useDroppable({
    id: droppableId ?? `readonly-${status}`,
    disabled: droppableId === undefined || disallowed,
  });

  return (
    <div
      ref={droppableId !== undefined ? droppable.setNodeRef : undefined}
      data-board-column={status}
      data-testid={`board-column-${status}`}
      {...(droppableId !== undefined ? { "data-droppable": "true" } : {})}
      className={`flex w-72 flex-none flex-col rounded-lg bg-gray-200/60 p-2 ${
        disallowed ? "opacity-50 ring-2 ring-dashed ring-red-300" : ""
      }`}
      aria-label={`${STATUS_LABELS[status] ?? status} column`}
    >
      <div className="flex items-center justify-between px-2 py-1">
        <h2 className="text-sm font-semibold text-gray-700">
          {STATUS_LABELS[status] ?? status}
        </h2>
        <span
          data-testid={`column-count-${status}`}
          className="rounded-full bg-white px-2 py-0.5 text-xs font-medium text-gray-600"
        >
          {tickets.length}
        </span>
      </div>
      <div className="mt-2 flex flex-1 flex-col gap-2 overflow-y-auto">
        {tickets.length === 0 ? (
          <EmptyState
            icon={Inbox}
            title={`Nothing ${STATUS_LABELS[status] ?? status}`}
            message="No tickets in this column."
            className="p-4 text-xs"
          />
        ) : (
          tickets.map((ticket) => (
            <div key={ticket.id} data-ticket-card-wrapper={ticket.id}>
              {renderCard(ticket)}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
