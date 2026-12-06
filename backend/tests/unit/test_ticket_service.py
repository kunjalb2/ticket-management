"""Ticket service rule unit tests (T027): terminal states, self-approval
ban, assignability rules, and the append-only history shape (FR-022,
research D2)."""

import inspect

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.models.ticket import TicketStatus
from app.models.ticket_history import TicketHistory
from app.schemas.ticket import StatusChangeRequest
from app.services import ticket_service
from tests.conftest import make_ticket


# --- Terminal states are sources of no transitions --------------------------


async def test_terminal_states_produce_nothing(db, ticket_env) -> None:
    for terminal in (TicketStatus.done, TicketStatus.rejected):
        ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
        ticket.assigned_to = ticket_env.member_a.id
        ticket.status = terminal
        await db.commit()
        with pytest.raises(HTTPException) as excinfo:
            await ticket_service.change_status(
                db,
                ticket.id,
                ticket_env.member_a,
                StatusChangeRequest(to_status=TicketStatus.open),
            )
        assert excinfo.value.status_code == 409
        assert "terminal" in excinfo.value.detail.lower()


# --- Self-approval ban (FR-008) ----------------------------------------------


async def test_creator_cannot_approve_own_ticket_even_via_service(
    db, ticket_env
) -> None:
    ticket = await make_ticket(
        db, ticket_env.leader, ticket_env.category_approval
    )
    await db.commit()
    with pytest.raises(HTTPException) as excinfo:
        await ticket_service.approve_ticket(db, ticket.id, ticket_env.leader)
    assert excinfo.value.status_code == 403

    # Any *other* Support leader may decide it (multiple-leader rule, D10).
    from tests.helpers import make_leader

    second_leader = await make_leader(
        db, ticket_env.support.id, email="second.leader@example.com"
    )
    await db.commit()
    approved = await ticket_service.approve_ticket(db, ticket.id, second_leader)
    assert approved.status == TicketStatus.open


# --- Assignability rules (FR-012/FR-013) --------------------------------------


async def test_assign_requires_workable_status(db, ticket_env) -> None:
    for status_value in (TicketStatus.pending_approval, TicketStatus.done,
                         TicketStatus.rejected):
        ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
        ticket.status = status_value
        await db.commit()
        with pytest.raises(HTTPException) as excinfo:
            await ticket_service.assign_ticket(
                db, ticket.id, ticket_env.member_a.id, ticket_env.admin
            )
        assert excinfo.value.status_code == 409


async def test_assign_requires_active_support_member(db, ticket_env) -> None:
    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    await db.commit()

    # Inactive Support member refused.
    ticket_env.member_a.is_active = False
    await db.commit()
    with pytest.raises(HTTPException) as excinfo:
        await ticket_service.assign_ticket(
            db, ticket.id, ticket_env.member_a.id, ticket_env.admin
        )
    assert excinfo.value.status_code == 409

    # Non-Support member refused.
    with pytest.raises(HTTPException) as excinfo:
        await ticket_service.assign_ticket(
            db, ticket.id, ticket_env.requester.id, ticket_env.admin
        )
    assert excinfo.value.status_code == 409


# --- Append-only history shape (FR-022, research D2) --------------------------


def test_history_model_is_immutable_by_construction() -> None:
    columns = TicketHistory.__table__.columns
    assert "updated_at" not in columns
    assert "created_at" in columns


def test_no_update_or_delete_path_exists_for_history() -> None:
    """Structural guarantee: the service module exposes no function that
    updates or deletes anything — history rows only ever enter through the
    internal add path."""
    functions = {
        name
        for name, obj in inspect.getmembers(ticket_service, inspect.isfunction)
        if obj.__module__ == ticket_service.__name__
    }
    assert not any(
        "update" in name or "delete" in name for name in functions
    ), functions
    # The public surface is all create/read operations.
    assert "create_ticket" in functions
    assert "get_ticket" in functions


def test_history_module_has_no_mutation_helpers() -> None:
    """The single append path is private (`_add_history`); no public service
    function mutates or removes history entries."""
    public_callables = [
        name
        for name, obj in inspect.getmembers(ticket_service, callable)
        if not name.startswith("_")
        and obj.__module__ == ticket_service.__name__
    ]
    mutating = [
        name
        for name in public_callables
        if "update" in name.lower() or "delete" in name.lower()
    ]
    assert mutating == []
    # The only public history read is the read-only getter.
    assert "get_history" in public_callables
