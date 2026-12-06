import { useState } from "react";
import {
  DndContext,
  KeyboardSensor,
  PointerSensor,
  closestCenter,
  useSensor,
  useSensors,
  type DragEndEvent,
  type DragStartEvent,
} from "@dnd-kit/core";
import { Link } from "react-router-dom";

import type { Ticket } from "../../../api/client";
import { useAuth } from "../../../auth/AuthContext";
import { SkeletonCards } from "../../../components/ui/Skeleton";
import { AlertCircle } from "lucide-react";
import BoardColumn from "./BoardColumn";
import TicketCard, { TicketCardBody } from "./TicketCard";
import { ALLOWED_TARGETS, MEMBER_BOARD_STATUSES, SUPPORT_BOARD_STATUSES } from "./boardRules";
import {
  boardVariantFor,
  groupByStatus,
  useBoardTickets,
} from "./useBoardTickets";

/**
 * The Kanban board (feature 009) — a routed, refresh-safe view of the
 * existing scoped ticket list (research D2). Support members get the
 * draggable board of tickets assigned to them; every other member gets a
 * read-only journey board of the tickets they raised (FR-003/FR-004).
 */
export default function TicketBoardPage() {
  const { user } = useAuth();
  const variant = boardVariantFor(user?.team?.name);
  return variant === "support" ? <SupportBoard /> : <MemberBoard />;
}

function BoardSkeleton() {
  return (
    <div className="overflow-x-auto">
      <SkeletonCards count={4} />
    </div>
  );
}

function BoardLoadError({ message }: { message?: string }) {
  return (
    <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
      <AlertCircle size={16} aria-hidden />
      <span>{message ?? "Failed to load board tickets"}</span>
    </div>
  );
}

/** Support variant (US1): four actionable columns, drag → status change. */
function SupportBoard() {
  const { tickets, query, moveTicket } = useBoardTickets("support");
  const [activeTicket, setActiveTicket] = useState<Ticket | null>(null);

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(KeyboardSensor)
  );

  const grouped = groupByStatus(tickets, "support");

  const handleDragStart = (event: DragStartEvent) => {
    setActiveTicket(
      tickets.find((t) => t.id === event.active.id) ?? null
    );
  };

  const handleDragEnd = (event: DragEndEvent) => {
    const ticket = tickets.find((t) => t.id === event.active.id);
    const target = event.over?.id;
    if (ticket && typeof target === "string") {
      moveTicket(ticket.id, ticket.status, target);
    }
    setActiveTicket(null);
  };

  // FR-009: columns outside the dragged card's ALLOWED_TARGETS render the
  // disallowed affordance and refuse the drop (the server re-checks anyway).
  const disallowedStatuses = activeTicket
    ? new Set(
        (SUPPORT_BOARD_STATUSES as readonly string[]).filter(
          (status) =>
            !ALLOWED_TARGETS[
              activeTicket.status as keyof typeof ALLOWED_TARGETS
            ]?.includes(status as never)
        )
      )
    : new Set<string>();

  if (query.isLoading) return <BoardSkeleton />;
  if (query.isError) return <BoardLoadError />;

  return (
    <div className="mx-auto max-w-none">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-gray-900">My Board</h1>
          <p className="text-sm text-gray-500">
            Tickets assigned to you — drag a card to change its status.
          </p>
        </div>
        <Link
          to="/tickets"
          className="text-sm text-blue-600 underline hover:text-blue-800"
        >
          List view
        </Link>
      </div>
      <DndContext
        sensors={sensors}
        collisionDetection={closestCenter}
        onDragStart={handleDragStart}
        onDragEnd={handleDragEnd}
        onDragCancel={() => setActiveTicket(null)}
        accessibility={{
          screenReaderInstructions: {
            draggable:
              "To pick up a ticket, press Space. While dragging, use the arrow keys to move it toward a column. Press Space again to drop it, or press Escape to cancel.",
          },
        }}
      >
        <div
          className="flex gap-4 overflow-x-auto pb-4"
          data-testid="board-container"
        >
          {SUPPORT_BOARD_STATUSES.map((status) => (
            <BoardColumn
              key={status}
              status={status}
              tickets={grouped[status]}
              disallowed={disallowedStatuses.has(status)}
              droppableId={status}
              renderCard={(ticket) => <TicketCard ticket={ticket} />}
            />
          ))}
        </div>
      </DndContext>
    </div>
  );
}

/** Member variant (US2): read-only journey board of the user's own tickets
 * across all six statuses; cards click through to the detail page. */
function MemberBoard() {
  const { tickets, query } = useBoardTickets("member");
  const grouped = groupByStatus(tickets, "member");

  if (query.isLoading) return <BoardSkeleton />;
  if (query.isError) return <BoardLoadError />;

  return (
    <div className="mx-auto max-w-none">
      <div className="mb-4">
        <h1 className="text-xl font-semibold text-gray-900">My Tickets Board</h1>
        <p className="text-sm text-gray-500">
          Tickets you raised, from request to resolution. Open a card for
          details and updates.
        </p>
      </div>
      <div
        className="flex gap-4 overflow-x-auto pb-4"
        data-testid="board-container"
      >
        {MEMBER_BOARD_STATUSES.map((status) => (
          <BoardColumn
            key={status}
            status={status}
            tickets={grouped[status]}
            renderCard={(ticket) => <ReadonlyCard ticket={ticket} />}
          />
        ))}
      </div>
    </div>
  );
}

/** Read-only member card — no drag source, click navigates (FR-005/FR-021). */
function ReadonlyCard({ ticket }: { ticket: Ticket }) {
  return (
    <Link
      to={`/tickets/${ticket.id}`}
      data-testid={`ticket-card-${ticket.id}`}
      className="block rounded-lg focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500"
    >
      <TicketCardBody ticket={ticket} variant="member" />
    </Link>
  );
}
