"""Exhaustive state-machine unit tests (T003 — FR-018, research D3).

All 30 ordered pairs of the six TicketStatus values are checked against the
seven legal edges; DONE and REJECTED are terminal (FR-020) because they map
to empty successor sets, not because of special-case branching.
"""

import pytest

from app.models.ticket import TicketStatus
from app.services import ticket_state_machine


LEGAL_EDGES = {
    (TicketStatus.pending_approval, TicketStatus.open),
    (TicketStatus.pending_approval, TicketStatus.rejected),
    (TicketStatus.open, TicketStatus.in_progress),
    (TicketStatus.in_progress, TicketStatus.on_hold),
    (TicketStatus.on_hold, TicketStatus.in_progress),
    (TicketStatus.in_progress, TicketStatus.done),
    (TicketStatus.on_hold, TicketStatus.done),
}


def test_transitions_constant_is_exactly_fr018() -> None:
    assert ticket_state_machine.TRANSITIONS == {
        status: frozenset(
            target
            for (source, target) in LEGAL_EDGES
            if source == status
        )
        for status in TicketStatus
    }


@pytest.mark.parametrize("source", list(TicketStatus))
def test_legal_next_matches_edge_list(source: TicketStatus) -> None:
    expected = {t for (s, t) in LEGAL_EDGES if s == source}
    assert ticket_state_machine.legal_next(source) == expected


def test_terminal_states_have_empty_successor_sets() -> None:
    assert ticket_state_machine.legal_next(TicketStatus.done) == frozenset()
    assert ticket_state_machine.legal_next(TicketStatus.rejected) == frozenset()


@pytest.mark.parametrize(
    "source,target", sorted(LEGAL_EDGES, key=lambda e: (e[0].value, e[1].value))
)
def test_every_legal_edge_is_accepted(
    source: TicketStatus, target: TicketStatus
) -> None:
    ticket_state_machine.assert_transition(source, target)  # must not raise


@pytest.mark.parametrize(
    "source,target",
    [
        (s, t)
        for s in TicketStatus
        for t in TicketStatus
        if (s, t) not in LEGAL_EDGES
    ],
)
def test_every_illegal_pair_is_refused(
    source: TicketStatus, target: TicketStatus
) -> None:
    with pytest.raises(ValueError) as excinfo:
        ticket_state_machine.assert_transition(source, target)
    message = str(excinfo.value)
    for legal in ticket_state_machine.legal_next(source):
        assert legal.value in message  # names the legal successors (SC-003)
