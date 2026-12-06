"""Notification endpoint contract tests (contracts/api.md, feature 008 — T027).

Covers recipient-scoped listing, unread count, mark-read (owner-only 404),
and the comment-post triggers: participant notified, no self-notification,
no bystander notifications (FR-021), distinguishable question type (FR-019).
"""

from sqlalchemy import select

from app.models.notification import Notification
from tests.conftest import login_as, make_ticket  # noqa: F401 — fixture import


async def _assigned_ticket(db, ticket_env):
    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    ticket.assigned_to = ticket_env.member_a.id
    await db.commit()
    return ticket


async def _post_comment(client, ticket_id: int, body: str, is_question=False):
    return await client.post(
        f"/api/tickets/{ticket_id}/comments",
        json={"body": body, "is_question": is_question},
    )


# --- triggers ---------------------------------------------------------------------


async def test_support_comment_notifies_creator_only(client, db, ticket_env) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.member_a)
    res = await _post_comment(client, ticket.id, "What OS are you on?")
    assert res.status_code == 201

    await login_as(client, db, ticket_env.requester)
    out = await client.get("/api/notifications")
    assert out.status_code == 200, out.text
    body = out.json()
    assert body["unread_count"] == 1
    assert len(body["items"]) == 1
    n = body["items"][0]
    assert n["type"] == "comment"
    assert n["message"] == "New comment on ticket #%d" % ticket.id
    assert n["ticket_id"] == ticket.id
    assert n["is_read"] is False

    # Bystander leader/admin get NOTHING (FR-021, SC-003).
    for bystander in (ticket_env.other_leader, ticket_env.leader, ticket_env.admin):
        await login_as(client, db, bystander)
        out = await client.get("/api/notifications")
        assert out.json()["items"] == []


async def test_question_comment_distinguishable_for_creator(
    client, db, ticket_env
) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.member_a)
    await _post_comment(client, ticket.id, "Need OS details", is_question=True)
    await login_as(client, db, ticket_env.requester)
    out = await client.get("/api/notifications")
    n = out.json()["items"][0]
    assert n["type"] == "question"  # SC-004: distinguishable
    assert n["message"] == "New question on your ticket #%d" % ticket.id


async def test_creator_comment_notifies_assignee_not_self(
    client, db, ticket_env
) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.requester)
    await _post_comment(client, ticket.id, "Adding details")
    await login_as(client, db, ticket_env.member_a)
    out = await client.get("/api/notifications")
    items = out.json()["items"]
    assert len(items) == 1
    # The notification is for the assignee, not the author:
    rows = (
        (await db.execute(select(Notification)))
        .scalars()
        .all()
    )
    assert len(rows) == 1
    assert rows[0].recipient_id == ticket_env.member_a.id
    assert rows[0].recipient_id != ticket_env.requester.id


async def test_unassigned_creator_comment_no_notification(
    client, db, ticket_env
) -> None:
    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    await login_as(client, db, ticket_env.requester)
    await _post_comment(client, ticket.id, "Anyone there?")
    rows = (await db.execute(select(Notification))).scalars().all()
    assert rows == []


# --- list / unread-count / mark-read ----------------------------------------------


async def test_list_is_recipient_scoped_and_recent_first(
    client, db, ticket_env
) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.member_a)
    await _post_comment(client, ticket.id, "first")
    await _post_comment(client, ticket.id, "second")

    await login_as(client, db, ticket_env.requester)
    out = await client.get("/api/notifications")
    items = out.json()["items"]
    assert len(items) == 2
    assert out.json()["unread_count"] == 2
    # Most recent first (same message text → distinguish via comment ids).
    assert items[0]["comment_id"] > items[1]["comment_id"]

    count = await client.get("/api/notifications/unread-count")
    assert count.status_code == 200
    assert count.json() == {"unread_count": 2}


async def test_mark_read_flow_and_cross_user_404(client, db, ticket_env) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.member_a)
    await _post_comment(client, ticket.id, "ping")
    rows = (await db.execute(select(Notification))).scalars().all()
    notification_id = rows[0].id

    # Another user cannot see or mark it — indistinguishable 404.
    await login_as(client, db, ticket_env.member_b)
    res = await client.post(f"/api/notifications/{notification_id}/read")
    assert res.status_code == 404

    # Owner marks it read — idempotent 200s, unread count drops.
    await login_as(client, db, ticket_env.requester)
    res = await client.post(f"/api/notifications/{notification_id}/read")
    assert res.status_code == 200
    assert res.json()["is_read"] is True
    res = await client.post(f"/api/notifications/{notification_id}/read")
    assert res.status_code == 200
    count = await client.get("/api/notifications/unread-count")
    assert count.json() == {"unread_count": 0}


async def test_unknown_notification_404(client, db, ticket_env) -> None:
    await login_as(client, db, ticket_env.requester)
    res = await client.post("/api/notifications/99999/read")
    assert res.status_code == 404


async def test_notification_endpoints_401_unauthenticated(
    client, db, ticket_env
) -> None:
    assert (await client.get("/api/notifications")).status_code == 401
    assert (
        await client.get("/api/notifications/unread-count")
    ).status_code == 401
    assert (await client.post("/api/notifications/1/read")).status_code == 401


# --- read-all (feature 012, T003) ---------------------------------------------------


async def test_read_all_marks_every_unread_and_reports_counts(
    client, db, ticket_env
) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.member_a)
    await _post_comment(client, ticket.id, "one")
    await _post_comment(client, ticket.id, "two")
    await _post_comment(client, ticket.id, "three")

    await login_as(client, db, ticket_env.requester)
    res = await client.post("/api/notifications/read-all")
    assert res.status_code == 200, res.text
    # Exact response schema — no extra fields (contracts/api.md).
    assert res.json() == {"marked_count": 3, "unread_count": 0}


async def test_read_all_requires_authentication(client, db, ticket_env) -> None:
    assert (await client.post("/api/notifications/read-all")).status_code == 401


async def test_read_all_reflected_in_listing(client, db, ticket_env) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.member_a)
    await _post_comment(client, ticket.id, "a")
    await _post_comment(client, ticket.id, "b")

    await login_as(client, db, ticket_env.requester)
    res = await client.post("/api/notifications/read-all")
    assert res.status_code == 200

    out = await client.get("/api/notifications")
    body = out.json()
    assert body["unread_count"] == 0
    assert len(body["items"]) == 2
    assert all(n["is_read"] is True for n in body["items"])

    count = await client.get("/api/notifications/unread-count")
    assert count.json() == {"unread_count": 0}


async def test_read_all_is_idempotent(client, db, ticket_env) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.member_a)
    await _post_comment(client, ticket.id, "only")

    await login_as(client, db, ticket_env.requester)
    first = await client.post("/api/notifications/read-all")
    assert first.json() == {"marked_count": 1, "unread_count": 0}

    second = await client.post("/api/notifications/read-all")
    assert second.status_code == 200
    assert second.json() == {"marked_count": 0, "unread_count": 0}


# --- strictly personal scope (feature 012, T015 — US3) -------------------------------


async def _seed_mutual_unread(client, db, ticket_env):
    """Requester and member_a each hold one unread notification."""
    ticket = await _assigned_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.member_a)
    await _post_comment(client, ticket.id, "to requester")  # → requester unread
    await login_as(client, db, ticket_env.requester)
    await _post_comment(client, ticket.id, "to assignee")  # → member_a unread
    return ticket


async def test_read_all_is_scoped_to_acting_user(client, db, ticket_env) -> None:
    await _seed_mutual_unread(client, db, ticket_env)

    # User A (requester) marks all → only A's rows flip.
    await login_as(client, db, ticket_env.requester)
    res = await client.post("/api/notifications/read-all")
    assert res.status_code == 200
    assert res.json() == {"marked_count": 1, "unread_count": 0}

    # User B (member_a) keeps their own unread row untouched (FR-002).
    await login_as(client, db, ticket_env.member_a)
    out = await client.get("/api/notifications")
    body = out.json()
    assert body["unread_count"] == 1
    assert len(body["items"]) == 1
    assert body["items"][0]["is_read"] is False


async def test_read_all_without_session_mutates_nothing(
    client, db, ticket_env
) -> None:
    await _seed_mutual_unread(client, db, ticket_env)
    read_before = (
        (
            await db.execute(
                select(Notification).where(Notification.is_read.is_(True))
            )
        )
        .scalars()
        .all()
    )
    assert len(read_before) == 0

    # The seeding logins left a session cookie on this client — drop it so
    # the request is genuinely unauthenticated (FR-010).
    client.cookies.clear()
    res = await client.post("/api/notifications/read-all")
    assert res.status_code == 401

    read_after = (
        (
            await db.execute(
                select(Notification).where(Notification.is_read.is_(True))
            )
        )
        .scalars()
        .all()
    )
    assert len(read_after) == len(read_before) == 0


async def test_bulk_read_state_indistinguishable_from_per_item_read(
    client, db, ticket_env
) -> None:
    """FR-011: bulk-read rows are the same is_read=True state as per-item
    marks — no separate 'bulk-read' marker."""
    ticket = await _assigned_ticket(db, ticket_env)
    await login_as(client, db, ticket_env.member_a)
    await _post_comment(client, ticket.id, "n1")  # → requester
    await _post_comment(client, ticket.id, "n2")  # → requester

    await login_as(client, db, ticket_env.requester)
    items = (await client.get("/api/notifications")).json()["items"]
    assert len(items) == 2

    # Per-item mark the first…
    per_item = await client.post(f"/api/notifications/{items[0]['id']}/read")
    assert per_item.status_code == 200

    # …then bulk-read the rest: only the remaining unread row is counted,
    # and both rows end in the identical read state.
    bulk = await client.post("/api/notifications/read-all")
    assert bulk.json() == {"marked_count": 1, "unread_count": 0}

    out = (await client.get("/api/notifications")).json()
    assert out["unread_count"] == 0
    assert all(n["is_read"] is True for n in out["items"])
