"""Comment endpoint contract tests (contracts/api.md, feature 008 — T010).

Covers POST/GET /api/tickets/{id}/comments: shapes, status codes per viewer
role, validation failures, and the audit-history side effect.
"""

from sqlalchemy import select

from app.models.ticket_history import HistoryEventType, TicketHistory
from tests.conftest import login_as, make_ticket  # noqa: F401 — fixture import


async def _assigned_ticket(db, ticket_env):
    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    ticket.assigned_to = ticket_env.member_a.id
    await db.commit()
    return ticket


async def test_post_returns_comment_out_shape(client, db, ticket_env) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.member_a)
    res = await client.post(
        f"/api/tickets/{ticket.id}/comments",
        json={"body": "Need your OS and network type", "is_question": True},
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["body"] == "Need your OS and network type"
    assert body["is_question"] is True
    assert body["author"]["id"] == ticket_env.member_a.id
    assert body["author"]["full_name"] == ticket_env.member_a.full_name
    assert body["author"]["role"] == "team_member"
    assert body["created_at"]


async def test_get_returns_chronological_thread(client, db, ticket_env) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.member_a)
    await client.post(
        f"/api/tickets/{ticket.id}/comments", json={"body": "first"}
    )
    await login_as(client, db, ticket_env.requester)
    await client.post(
        f"/api/tickets/{ticket.id}/comments", json={"body": "second"}
    )
    res = await client.get(f"/api/tickets/{ticket.id}/comments")
    assert res.status_code == 200, res.text
    items = res.json()
    assert [c["body"] for c in items] == ["first", "second"]


async def test_post_and_get_unauthenticated_401(client, db, ticket_env) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    assert (await client.get(f"/api/tickets/{ticket.id}/comments")).status_code == 401
    res = await client.post(
        f"/api/tickets/{ticket.id}/comments", json={"body": "x"}
    )
    assert res.status_code == 401


async def test_out_of_scope_user_gets_403_on_read_and_post(
    client, db, ticket_env
) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.member_b)  # support, unassigned
    assert (await client.get(f"/api/tickets/{ticket.id}/comments")).status_code == 403
    res = await client.post(
        f"/api/tickets/{ticket.id}/comments", json={"body": "sneak"}
    )
    assert res.status_code == 403


async def test_unknown_ticket_404(client, db, ticket_env) -> None:
    await login_as(client, db, ticket_env.admin)
    assert (await client.get("/api/tickets/99999/comments")).status_code == 404
    res = await client.post("/api/tickets/99999/comments", json={"body": "x"})
    assert res.status_code == 404


async def test_blank_body_422(client, db, ticket_env) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.member_a)
    res = await client.post(
        f"/api/tickets/{ticket.id}/comments", json={"body": "   "}
    )
    assert res.status_code == 422


async def test_overlong_body_422(client, db, ticket_env) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.member_a)
    res = await client.post(
        f"/api/tickets/{ticket.id}/comments", json={"body": "x" * 5001}
    )
    assert res.status_code == 422


async def test_history_shows_commented_entry(client, db, ticket_env) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.member_a)
    res = await client.post(
        f"/api/tickets/{ticket.id}/comments", json={"body": "note"}
    )
    comment_id = res.json()["id"]

    await login_as(client, db, ticket_env.other_leader)  # scoped leader viewer
    history = await client.get(f"/api/tickets/{ticket.id}/history")
    assert history.status_code == 200, history.text
    commented = [
        e for e in history.json() if e["event_type"] == "commented"
    ]
    assert len(commented) == 1
    assert commented[0]["actor"]["id"] == ticket_env.member_a.id
    assert commented[0]["detail"] == {"comment_id": comment_id}
    # Audit rows confirm the same at the DB level.
    entries = (
        (
            await db.execute(
                select(TicketHistory).where(TicketHistory.ticket_id == ticket.id)
            )
        )
        .scalars()
        .all()
    )
    assert any(e.event_type is HistoryEventType.commented for e in entries)


async def test_ticket_detail_awaiting_response_lifecycle(
    client, db, ticket_env
) -> None:
    """SC-005: support question → awaiting true; creator plain reply → false."""
    ticket = await _assigned_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.member_a)
    await client.post(
        f"/api/tickets/{ticket.id}/comments",
        json={"body": "Need OS details", "is_question": True},
    )
    detail = await client.get(f"/api/tickets/{ticket.id}")
    assert detail.status_code == 200
    assert detail.json()["awaiting_response"] is True

    await login_as(client, db, ticket_env.requester)
    await client.post(
        f"/api/tickets/{ticket.id}/comments", json={"body": "Windows 11"}
    )
    detail = await client.get(f"/api/tickets/{ticket.id}")
    assert detail.json()["awaiting_response"] is False


# --- US3: leader/admin read visibility (T023) ------------------------------------


async def test_scoped_leader_reads_and_posts(client, db, ticket_env) -> None:
    """Dev Team Leader sees the thread of a ticket created by their team
    member and can post (FR-001 — no read-only tier)."""
    ticket = await _assigned_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.member_a)
    await client.post(
        f"/api/tickets/{ticket.id}/comments",
        json={"body": "Flagged from support", "is_question": True},
    )
    await login_as(client, db, ticket_env.other_leader)
    thread = await client.get(f"/api/tickets/{ticket.id}/comments")
    assert thread.status_code == 200, thread.text
    items = thread.json()
    assert len(items) == 1
    assert items[0]["is_question"] is True  # full read incl. question flag

    res = await client.post(
        f"/api/tickets/{ticket.id}/comments", json={"body": "leader note"}
    )
    assert res.status_code == 201, res.text


async def test_support_leader_and_admin_read_any_thread(
    client, db, ticket_env
) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.member_a)
    await client.post(f"/api/tickets/{ticket.id}/comments", json={"body": "x"})
    for viewer in (ticket_env.leader, ticket_env.admin):
        await login_as(client, db, viewer)
        thread = await client.get(f"/api/tickets/{ticket.id}/comments")
        assert thread.status_code == 200, thread.text
        assert len(thread.json()) == 1


async def test_leader_comment_not_expected_respondent(client, db, ticket_env) -> None:
    """A leader's comment never clears a question (semantics asserted in US2
    unit tests; here the API accepts the post and awaiting stays true)."""
    ticket = await _assigned_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.member_a)
    await client.post(
        f"/api/tickets/{ticket.id}/comments",
        json={"body": "Q from support", "is_question": True},
    )
    await login_as(client, db, ticket_env.other_leader)
    await client.post(
        f"/api/tickets/{ticket.id}/comments", json={"body": "bystander ping"}
    )
    detail = await client.get(f"/api/tickets/{ticket.id}")
    assert detail.json()["awaiting_response"] is True
