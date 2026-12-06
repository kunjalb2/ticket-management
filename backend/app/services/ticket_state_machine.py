"""Ticket lifecycle state machine (FR-018, research D3).

One constant table IS the spec's edge list — data, not conditionals. DONE
and REJECTED are terminal by construction (empty successor sets, FR-020).
Pure helpers only: the service calls `assert_transition` inside every
locked transaction and surfaces `legal_next` in error messages (SC-003).
"""

from app.models.ticket import TicketStatus

TRANSITIONS: dict[TicketStatus, frozenset[TicketStatus]] = {
    TicketStatus.pending_approval: frozenset(
        {TicketStatus.open, TicketStatus.rejected}
    ),
    TicketStatus.open: frozenset({TicketStatus.in_progress}),
    TicketStatus.in_progress: frozenset(
        {TicketStatus.on_hold, TicketStatus.done}
    ),
    TicketStatus.on_hold: frozenset(
        {TicketStatus.in_progress, TicketStatus.done}
    ),
    TicketStatus.done: frozenset(),
    TicketStatus.rejected: frozenset(),
}


def legal_next(current: TicketStatus) -> frozenset[TicketStatus]:
    """The legal successor statuses for `current` (empty when terminal)."""
    return TRANSITIONS[current]


def assert_transition(current: TicketStatus, target: TicketStatus) -> None:
    """Raise ValueError naming the legal moves unless current→target is legal."""
    successors = legal_next(current)
    if target not in successors:
        legal = (
            ", ".join(sorted(s.value for s in successors))
            if successors
            else "none (terminal status)"
        )
        raise ValueError(
            f"Illegal transition {current.value} → {target.value}; "
            f"legal next status: {legal}"
        )
