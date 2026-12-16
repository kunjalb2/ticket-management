"""Comment business rules (feature 008, research D11/D2).

Visibility: every read/post path resolves the ticket through
`ticket_service.get_ticket` — comment access is never broader than ticket
view access (FR-002), by construction rather than duplicated predicates.

Immutability: there is no update or delete function here and none may be
added (FR-009) — the thread and its audit entries are append-only.

Transaction shape (research D2): comment row + `commented` history entry are
written and committed together (notifications join this transaction in
US4/T029).
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.ticket import Ticket
from app.models.ticket_comment import TicketComment
from app.models.ticket_history import HistoryEventType, TicketHistory
from app.models.user import User
from app.schemas.comment import CommentCreate
from app.services import notification_service
from app.services import ticket_service


async def post_comment(
    db: AsyncSession, viewer: User, ticket_id: int, data: CommentCreate
) -> TicketComment:
    ticket = await ticket_service.get_ticket(db, viewer, ticket_id)
    body = data.body.strip()  # defense-in-depth with the schema validator
    comment = TicketComment(
        ticket_id=ticket.id,
        author_id=viewer.id,
        body=body,
        is_question=data.is_question,
    )
    db.add(comment)
    await db.flush()  # assign comment.id for the audit detail
    db.add(
        TicketHistory(
            ticket_id=ticket.id,
            event_type=HistoryEventType.commented,
            actor_id=viewer.id,
            detail={"comment_id": comment.id},
        )
    )
    # Participant notifications join the SAME transaction (FR-031, research
    # D2) — rows only, no external channel, so the commit cannot half-land.
    await notification_service.create_for_comment(db, comment, ticket)
    await db.commit()
    await db.refresh(comment)
    return comment


async def list_comments(
    db: AsyncSession, viewer: User, ticket_id: int
) -> list[TicketComment]:
    ticket = await ticket_service.get_ticket(db, viewer, ticket_id)
    stmt = (
        select(TicketComment)
        .where(TicketComment.ticket_id == ticket.id)
        .options(selectinload(TicketComment.author))
        .order_by(TicketComment.created_at.asc(), TicketComment.id.asc())
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


def compute_awaiting_response(
    comments: list[TicketComment], ticket: Ticket
) -> bool:
    """True while at least one Question's expected respondent has posted no
    comment after it (research D1, FR-013..FR-016).

    Pure function — safe for unit tests without a database. Ordering key is
    (created_at, id); a None created_at (in-memory row) sorts first.

    Expected respondent: the ticket creator, unless the question author IS
    the creator, in which case the assigned support member. Bystanders
    (leaders/admins) never clear a question; a creator-asked question on an
    unassigned ticket has no respondent and is never awaiting.
    """
    ordered = sorted(
        comments,
        key=lambda c: (c.created_at is not None, c.created_at, c.id),
    )
    for index, question in enumerate(ordered):
        if not question.is_question:
            continue
        respondent_id = (
            ticket.assigned_to
            if question.author_id == ticket.created_by
            else ticket.created_by
        )
        if respondent_id is None:
            continue  # no respondent exists → never awaiting (FR-016)
        answered = any(
            later.author_id == respondent_id
            for later in ordered[index + 1 :]
        )
        if not answered:
            return True
    return False


async def ticket_is_awaiting_response(
    db: AsyncSession, ticket: Ticket
) -> bool:
    comments = (
        await db.execute(
            select(TicketComment).where(TicketComment.ticket_id == ticket.id)
        )
    ).scalars().all()
    return compute_awaiting_response(list(comments), ticket)


def find_unanswered_question_id(
    comments: list[TicketComment], ticket: Ticket
) -> int | None:
    """The id of the FIRST unanswered question, else None — the same loop as
    `compute_awaiting_response`, returning the offending comment's id
    instead of a bool (feature 016: the condition fingerprint, research
    D9). Pure function — same ordering key and respondent rule."""
    ordered = sorted(
        comments,
        key=lambda c: (c.created_at is not None, c.created_at, c.id),
    )
    for index, question in enumerate(ordered):
        if not question.is_question:
            continue
        respondent_id = (
            ticket.assigned_to
            if question.author_id == ticket.created_by
            else ticket.created_by
        )
        if respondent_id is None:
            continue  # no respondent exists → never awaiting (FR-016)
        answered = any(
            later.author_id == respondent_id
            for later in ordered[index + 1 :]
        )
        if not answered:
            return question.id
    return None


async def unanswered_question_map(
    db: AsyncSession, tickets: list[Ticket]
) -> dict[int, int | None]:
    """Batched unanswered-question ids for escalation detection (feature
    016, research D5) — ONE query fetches every comment for all ticket ids,
    grouped per ticket and run through the pure
    `find_unanswered_question_id` (never N+1). Identical respondent
    semantics as `awaiting_response_map`: a non-None id implies awaiting."""
    if not tickets:
        return {}
    ticket_ids = [t.id for t in tickets]
    result = await db.execute(
        select(TicketComment).where(TicketComment.ticket_id.in_(ticket_ids))
    )
    by_ticket: dict[int, list[TicketComment]] = {t.id: [] for t in tickets}
    for comment in result.scalars():
        by_ticket[comment.ticket_id].append(comment)
    return {
        t.id: find_unanswered_question_id(by_ticket[t.id], t) for t in tickets
    }


async def awaiting_response_map(
    db: AsyncSession, tickets: list[Ticket]
) -> dict[int, bool]:
    """Feature 009 (research D3): batched awaiting-response computation for
    list payloads — ONE query fetches every comment for all ticket ids,
    grouped per ticket and run through the pure `compute_awaiting_response`
    (never N+1). Results are identical to `ticket_is_awaiting_response` per
    ticket (data-model.md validation rule 4)."""
    if not tickets:
        return {}
    ticket_ids = [t.id for t in tickets]
    result = await db.execute(
        select(TicketComment).where(TicketComment.ticket_id.in_(ticket_ids))
    )
    by_ticket: dict[int, list[TicketComment]] = {t.id: [] for t in tickets}
    for comment in result.scalars():
        by_ticket[comment.ticket_id].append(comment)
    return {
        t.id: compute_awaiting_response(by_ticket[t.id], t) for t in tickets
    }
