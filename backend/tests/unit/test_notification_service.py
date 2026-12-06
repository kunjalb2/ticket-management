"""Notification service rule unit tests (feature 008 — T026, research D3).

Recipient rule: author=creator → assignee; author=anyone else → creator;
unassigned + creator author → nobody; never the author (self); type is
`question` iff is_question AND recipient is the ticket creator; messages are
rendered at write time. Recipient-rule tests are pure — no database; the
`mark_all_read` bulk-read tests (feature 012) use the shared `db` fixture.
"""

from app.models.notification import NotificationType
from app.models.ticket import Ticket
from tests.conftest import make_ticket  # noqa: F401 — fixture helper
from app.services import notification_service


# Cast: creator=5, assignee=7, bystander leader=9.
CREATOR, ASSIGNEE, BYSTANDER = 5, 7, 9


def _ticket(created_by: int = CREATOR, assigned_to: int | None = ASSIGNEE) -> Ticket:
    return Ticket(id=16, created_by=created_by, assigned_to=assigned_to)


def _comment(author_id: int, is_question: bool = False):
    from app.models.ticket_comment import TicketComment

    return TicketComment(
        id=1, ticket_id=16, author_id=author_id, body="c", is_question=is_question
    )


# --- recipient rule ----------------------------------------------------------------


def test_recipient_creator_author_notifies_assignee() -> None:
    assert notification_service.recipients_for_comment(
        _ticket(), CREATOR
    ) == [ASSIGNEE]


def test_recipient_other_author_notifies_creator() -> None:
    for author in (ASSIGNEE, BYSTANDER, 99):
        assert notification_service.recipients_for_comment(
            _ticket(), author
        ) == [CREATOR]


def test_recipient_creator_author_unassigned_notifies_nobody() -> None:
    assert notification_service.recipients_for_comment(
        _ticket(assigned_to=None), CREATOR
    ) == []


def test_recipient_never_the_author() -> None:
    for author in (CREATOR, ASSIGNEE):
        assert author not in notification_service.recipients_for_comment(
            _ticket(), author
        )


# --- message rendering + type (write-time, research D3) -----------------------------


def test_question_type_and_message_for_creator_recipient() -> None:
    notifications = notification_service.build_for_comment(_comment(7, True), _ticket())
    assert len(notifications) == 1
    n = notifications[0]
    assert n.recipient_id == CREATOR
    assert n.type is NotificationType.question
    assert n.message == "New question on your ticket #16"
    assert n.ticket_id == 16
    assert n.comment_id == 1
    assert n.is_read is False


def test_plain_comment_type_and_message() -> None:
    notifications = notification_service.build_for_comment(
        _comment(CREATOR, False), _ticket()
    )
    assert len(notifications) == 1
    n = notifications[0]
    assert n.recipient_id == ASSIGNEE
    assert n.type is NotificationType.comment
    assert n.message == "New comment on ticket #16"


def test_question_by_bystander_still_question_for_creator() -> None:
    """`question` type whenever the recipient is the creator (FR-019) —
    regardless of which role flagged the comment."""
    notifications = notification_service.build_for_comment(
        _comment(BYSTANDER, True), _ticket(assigned_to=None)
    )
    assert len(notifications) == 1
    assert notifications[0].type is NotificationType.question


def test_question_to_assignee_is_plain_comment() -> None:
    """A creator-flagged question notifies the assignee as a plain comment."""
    notifications = notification_service.build_for_comment(
        _comment(CREATOR, True), _ticket()
    )
    assert len(notifications) == 1
    assert notifications[0].recipient_id == ASSIGNEE
    assert notifications[0].type is NotificationType.comment


def test_unassigned_creator_comment_builds_nothing() -> None:
    assert (
        notification_service.build_for_comment(
            _comment(CREATOR, False), _ticket(assigned_to=None)
        )
        == []
    )


# --- mark_all_read (feature 012, T002) ----------------------------------------------
# Bulk read: recipient-scoped UPDATE flipping every unread row of the acting
# user to is_read=True; already-read rows untouched; accurate count;
# idempotent (second call → 0); never touches another user's rows (FR-002).


async def test_mark_all_read_flips_all_unread_rows(db, ticket_env) -> None:
    from tests.helpers import make_user

    from app.models.notification import Notification

    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    user = await make_user(db, email="bulk.a@example.com")
    rows = [
        Notification(recipient_id=user.id, type="comment", message=f"m{i}",
                     ticket_id=ticket.id, comment_id=None, is_read=False)
        for i in range(3)
    ]
    db.add_all(rows)
    await db.flush()

    from app.services import notification_service

    marked = await notification_service.mark_all_read(db, user)

    assert marked == 3
    await db.refresh(rows[0])
    await db.refresh(rows[2])
    assert all(r.is_read for r in rows)


async def test_mark_all_read_leaves_already_read_rows_untouched(
    db, ticket_env
) -> None:
    from tests.helpers import make_user

    from app.models.notification import Notification

    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    user = await make_user(db, email="bulk.b@example.com")
    read_row = Notification(recipient_id=user.id, type="comment", message="r",
                            ticket_id=ticket.id, comment_id=None, is_read=True)
    db.add(read_row)
    await db.flush()
    read_before = read_row.is_read

    from app.services import notification_service

    marked = await notification_service.mark_all_read(db, user)

    assert marked == 0
    await db.refresh(read_row)
    assert read_row.is_read == read_before is True


async def test_mark_all_read_returns_accurate_count_mixed_rows(
    db, ticket_env
) -> None:
    """Mixed unread/read rows: count reflects only the flipped rows."""
    from tests.helpers import make_user

    from app.models.notification import Notification

    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    user = await make_user(db, email="bulk.c@example.com")
    db.add_all(
        [
            Notification(recipient_id=user.id, type="comment", message="u1",
                         ticket_id=ticket.id, comment_id=None, is_read=False),
            Notification(recipient_id=user.id, type="comment", message="r1",
                         ticket_id=ticket.id, comment_id=None, is_read=True),
            Notification(recipient_id=user.id, type="comment", message="u2",
                         ticket_id=ticket.id, comment_id=None, is_read=False),
        ]
    )
    await db.flush()

    from app.services import notification_service

    assert await notification_service.mark_all_read(db, user) == 2
    # Idempotent second call (FR-008): nothing left to mark.
    assert await notification_service.mark_all_read(db, user) == 0


async def test_mark_all_read_is_scoped_to_acting_user(db, ticket_env) -> None:
    """User A's bulk read never touches user B's rows (FR-002)."""
    from tests.helpers import make_user

    from app.models.notification import Notification

    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    user_a = await make_user(db, email="bulk.a2@example.com")
    user_b = await make_user(db, email="bulk.b2@example.com")
    a_rows = [
        Notification(recipient_id=user_a.id, type="comment", message="a",
                     ticket_id=ticket.id, comment_id=None, is_read=False)
        for _ in range(2)
    ]
    b_rows = [
        Notification(recipient_id=user_b.id, type="comment", message="b",
                     ticket_id=ticket.id, comment_id=None, is_read=False)
        for _ in range(2)
    ]
    db.add_all(a_rows + b_rows)
    await db.flush()

    from app.services import notification_service

    marked = await notification_service.mark_all_read(db, user_a)

    assert marked == 2
    await db.refresh(b_rows[0])
    await db.refresh(b_rows[1])
    assert all(r.is_read is False for r in b_rows)


# --- Status-change notifications (feature 009, research D5) ------------------------
# Recipient rule mirrors `recipients_for_comment`: actor is the assignee →
# the creator; actor is the creator → the assignee; never the actor, never
# leaders/admins; unassigned ticket + creator actor → nobody. Messages are
# rendered at write time; type is `status_changed`; `comment_id` is None.


def _status(ticket_id: int):
    from app.models.ticket import TicketStatus

    return TicketStatus.on_hold


def test_status_change_actor_assignee_notifies_creator() -> None:
    from app.services import notification_service

    rows = notification_service.build_for_status_change(
        _ticket(), actor_id=ASSIGNEE, to_status=_status(16)
    )
    assert len(rows) == 1
    assert rows[0].recipient_id == CREATOR


def test_status_change_actor_creator_notifies_assignee() -> None:
    from app.services import notification_service

    rows = notification_service.build_for_status_change(
        _ticket(), actor_id=CREATOR, to_status=_status(16)
    )
    assert len(rows) == 1
    assert rows[0].recipient_id == ASSIGNEE


def test_status_change_actor_is_never_recipient() -> None:
    from app.services import notification_service

    for actor in (CREATOR, ASSIGNEE):
        rows = notification_service.build_for_status_change(
            _ticket(), actor_id=actor, to_status=_status(16)
        )
        assert all(row.recipient_id != actor for row in rows)


def test_status_change_unassigned_creator_actor_notifies_nobody() -> None:
    from app.services import notification_service

    assert (
        notification_service.build_for_status_change(
            _ticket(assigned_to=None), actor_id=CREATOR, to_status=_status(16)
        )
        == []
    )


def test_status_change_type_message_and_metadata() -> None:
    from app.models.ticket import TicketStatus
    from app.services import notification_service

    rows = notification_service.build_for_status_change(
        _ticket(), actor_id=ASSIGNEE, to_status=TicketStatus.in_progress
    )
    assert len(rows) == 1
    n = rows[0]
    assert n.type is NotificationType.status_changed
    assert n.message == "Ticket #16 status changed to in_progress"
    assert n.comment_id is None
    assert n.ticket_id == 16
    assert n.is_read is False
