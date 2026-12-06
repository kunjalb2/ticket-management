"""`change_status` source/audit behavior (feature 009 — T004, contracts §1).

`source="board"` → history row `status_changed` with `detail == {"source":
"board"}`; no `source` → `detail is None` (byte-identical to today's rows).
The `status_changed` notification row commits in the SAME transaction as the
status write; an illegal transition is still a 409 with no notification.
"""

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.models.notification import Notification
from app.models.ticket import TicketStatus
from app.models.ticket_history import HistoryEventType, TicketHistory
from app.schemas.ticket import StatusChangeRequest
from app.services import ticket_service
from tests.conftest import make_ticket


async def _assigned_ticket(db, ticket_env):
    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    ticket.assigned_to = ticket_env.member_a.id
    ticket.status = TicketStatus.in_progress
    await db.commit()
    return ticket


async def test_board_source_writes_detail(db, ticket_env) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    await ticket_service.change_status(
        db,
        ticket.id,
        ticket_env.member_a,
        StatusChangeRequest(
            to_status=TicketStatus.on_hold, source="board"
        ),
    )
    rows = (
        (
            await db.execute(
                select(TicketHistory).where(
                    TicketHistory.ticket_id == ticket.id,
                    TicketHistory.event_type == HistoryEventType.status_changed,
                )
            )
        )
        .scalars()
        .all()
    )
    assert len(rows) == 1
    assert rows[0].from_status == TicketStatus.in_progress
    assert rows[0].to_status == TicketStatus.on_hold
    assert rows[0].detail == {"source": "board"}


async def test_no_source_keeps_detail_null(db, ticket_env) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    await ticket_service.change_status(
        db,
        ticket.id,
        ticket_env.member_a,
        StatusChangeRequest(to_status=TicketStatus.on_hold),
    )
    rows = (
        (
            await db.execute(
                select(TicketHistory).where(
                    TicketHistory.ticket_id == ticket.id,
                    TicketHistory.event_type == HistoryEventType.status_changed,
                )
            )
        )
        .scalars()
        .all()
    )
    assert len(rows) == 1
    assert rows[0].detail is None


async def test_notification_commits_with_status_write(db, ticket_env) -> None:
    """Creator receives exactly one unread `status_changed` notification,
    committed atomically with the status + history write."""
    ticket = await _assigned_ticket(db, ticket_env)
    await ticket_service.change_status(
        db,
        ticket.id,
        ticket_env.member_a,
        StatusChangeRequest(to_status=TicketStatus.on_hold, source="board"),
    )
    rows = (
        (
            await db.execute(
                select(Notification).where(
                    Notification.ticket_id == ticket.id
                )
            )
        )
        .scalars()
        .all()
    )
    assert len(rows) == 1
    assert rows[0].recipient_id == ticket_env.requester.id
    assert rows[0].is_read is False


async def test_illegal_transition_409_no_notification(db, ticket_env) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    with pytest.raises(HTTPException) as excinfo:
        await ticket_service.change_status(
            db,
            ticket.id,
            ticket_env.member_a,
            StatusChangeRequest(
                to_status=TicketStatus.open, source="board"
            ),
        )
    assert excinfo.value.status_code == 409
    notifications = (
        (await db.execute(select(Notification))).scalars().all()
    )
    assert notifications == []
