"""Board contract integration tests (feature 009 — T005, contracts/api.md).

Additive deltas only: (a) list responses populate `awaiting_response`
identically to the detail endpoint; (b) `POST /api/tickets/{id}/status`
accepts `source: "board"` and the history detail exposes it to viewers;
(c) a status change creates an unread `status_changed` notification for the
creator; (d) any `source` other than absent/"board" is 422; (e) permission
cases unchanged — non-assigned member 403, illegal transition 409.
"""

from sqlalchemy import select

from app.models.notification import Notification
from app.models.ticket import TicketStatus
from tests.conftest import login_as, make_ticket  # noqa: F401 — fixture import


async def _assigned_ticket(db, ticket_env, status: TicketStatus | None = None):
    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    ticket.assigned_to = ticket_env.member_a.id
    if status is not None:
        ticket.status = status
    await db.commit()
    return ticket


# --- (a) list awaiting_response parity ---------------------------------------------


async def test_list_awaiting_response_matches_detail(
    client, db, ticket_env
) -> None:
    awaiting = await _assigned_ticket(
        db, ticket_env, TicketStatus.in_progress
    )
    other = await _assigned_ticket(db, ticket_env, TicketStatus.open)
    await login_as(client, db, ticket_env.member_a)
    # A creator question left unanswered → the in_progress ticket is awaiting.
    res = await client.post(
        f"/api/tickets/{awaiting.id}/comments",
        json={"body": "Which OS?", "is_question": True},
    )
    assert res.status_code == 201, res.text

    listed = await client.get(
        f"/api/tickets?assigned_to={ticket_env.member_a.id}"
    )
    assert listed.status_code == 200, listed.text
    by_id = {t["id"]: t for t in listed.json()}
    assert len(by_id) == 2

    for ticket in (awaiting, other):
        detail = await client.get(f"/api/tickets/{ticket.id}")
        assert detail.status_code == 200, detail.text
        assert by_id[ticket.id]["awaiting_response"] == (
            detail.json()["awaiting_response"]
        )
    assert by_id[awaiting.id]["awaiting_response"] is True
    assert by_id[other.id]["awaiting_response"] is False


# --- (b) source: "board" accepted + exposed in history ------------------------------


async def test_status_with_board_source_and_history_detail(
    client, db, ticket_env
) -> None:
    ticket = await _assigned_ticket(db, ticket_env, TicketStatus.in_progress)
    await login_as(client, db, ticket_env.member_a)
    res = await client.post(
        f"/api/tickets/{ticket.id}/status",
        json={"to_status": "on_hold", "source": "board"},
    )
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "on_hold"

    history = await client.get(f"/api/tickets/{ticket.id}/history")
    assert history.status_code == 200, history.text
    status_rows = [
        h for h in history.json() if h["event_type"] == "status_changed"
    ]
    assert len(status_rows) == 1
    assert status_rows[0]["detail"] == {"source": "board"}
    assert status_rows[0]["from_status"] == "in_progress"
    assert status_rows[0]["to_status"] == "on_hold"


async def test_status_without_source_keeps_null_detail(
    client, db, ticket_env
) -> None:
    ticket = await _assigned_ticket(db, ticket_env, TicketStatus.in_progress)
    await login_as(client, db, ticket_env.member_a)
    res = await client.post(
        f"/api/tickets/{ticket.id}/status",
        json={"to_status": "on_hold"},
    )
    assert res.status_code == 200, res.text
    history = await client.get(f"/api/tickets/{ticket.id}/history")
    status_rows = [
        h for h in history.json() if h["event_type"] == "status_changed"
    ]
    assert status_rows[0]["detail"] is None


# --- (c) status_changed notification for the creator --------------------------------


async def test_status_change_notifies_creator_unread(
    client, db, ticket_env
) -> None:
    ticket = await _assigned_ticket(db, ticket_env, TicketStatus.in_progress)
    await login_as(client, db, ticket_env.member_a)
    res = await client.post(
        f"/api/tickets/{ticket.id}/status",
        json={"to_status": "on_hold", "source": "board"},
    )
    assert res.status_code == 200, res.text

    # The assignee's own notification list must not contain it (never self).
    own = await client.get("/api/notifications")
    assert own.status_code == 200, own.text
    assert all(
        n["type"] != "status_changed" for n in own.json()["items"]
    )

    # The creator sees one unread status_changed notification.
    await login_as(client, db, ticket_env.requester)
    creator_feed = await client.get("/api/notifications")
    assert creator_feed.status_code == 200, creator_feed.text
    items = creator_feed.json()["items"]
    status_notifications = [
        n for n in items if n["type"] == "status_changed"
    ]
    assert len(status_notifications) == 1
    n = status_notifications[0]
    assert n["ticket_id"] == ticket.id
    assert n["comment_id"] is None
    assert n["is_read"] is False
    assert n["message"] == f"Ticket #{ticket.id} status changed to on_hold"

    unread = await client.get("/api/notifications/unread-count")
    assert unread.status_code == 200, unread.text
    assert unread.json()["unread_count"] >= 1


# --- (d) source validation ----------------------------------------------------------


async def test_invalid_source_is_422(client, db, ticket_env) -> None:
    ticket = await _assigned_ticket(db, ticket_env, TicketStatus.in_progress)
    await login_as(client, db, ticket_env.member_a)
    res = await client.post(
        f"/api/tickets/{ticket.id}/status",
        json={"to_status": "on_hold", "source": "detail"},
    )
    assert res.status_code == 422


# --- (e) permission cases unchanged --------------------------------------------------


async def test_non_assigned_member_403(client, db, ticket_env) -> None:
    ticket = await _assigned_ticket(db, ticket_env, TicketStatus.in_progress)
    await login_as(client, db, ticket_env.member_b)
    res = await client.post(
        f"/api/tickets/{ticket.id}/status",
        json={"to_status": "on_hold", "source": "board"},
    )
    assert res.status_code == 403


async def test_illegal_transition_409(client, db, ticket_env) -> None:
    ticket = await _assigned_ticket(db, ticket_env, TicketStatus.done)
    await login_as(client, db, ticket_env.member_a)
    res = await client.post(
        f"/api/tickets/{ticket.id}/status",
        json={"to_status": "open", "source": "board"},
    )
    assert res.status_code == 409
