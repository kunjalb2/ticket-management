"""Notification business rules (feature 008, research D2/D3/D10).

Delivery model: notifications are rows written in the SAME transaction as
the comment that caused them — there is no external channel, so nothing
post-commit can fail (FR-032) and multi-recipient atomicity is trivial
(FR-031). Reads are always scoped to the authenticated recipient; a mark-read
on another user's notification is an indistinguishable 404 (no existence
leak, research D10).
"""

from typing import Any, cast

from sqlalchemy import func, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.notification import Notification, NotificationType
from app.models.ticket import Ticket, TicketStatus
from app.models.ticket_comment import TicketComment
from app.models.user import User
from fastapi import HTTPException, status


def recipients_for_comment(ticket: Ticket, author_id: int) -> list[int]:
    """The other direct participant (FR-018/FR-020/FR-022, research D3):
    author is the creator → the assignee (when assigned); anyone else → the
    creator. The author is never the recipient, leaders/admins never are."""
    if author_id == ticket.created_by:
        return [ticket.assigned_to] if ticket.assigned_to is not None else []
    return [ticket.created_by]


def build_for_comment(
    comment: TicketComment, ticket: Ticket
) -> list[Notification]:
    """Unsaved Notification rows for a freshly posted comment. `question`
    type is reserved for creator-recipient notifications (FR-019)."""
    rows: list[Notification] = []
    for recipient_id in recipients_for_comment(ticket, comment.author_id):
        is_question_for_creator = (
            comment.is_question and recipient_id == ticket.created_by
        )
        rows.append(
            Notification(
                recipient_id=recipient_id,
                type=(
                    NotificationType.question
                    if is_question_for_creator
                    else NotificationType.comment
                ),
                message=(
                    f"New question on your ticket #{ticket.id}"
                    if is_question_for_creator
                    else f"New comment on ticket #{ticket.id}"
                ),
                ticket_id=ticket.id,
                comment_id=comment.id,
                is_read=False,
            )
        )
    return rows


async def create_for_comment(
    db: AsyncSession, comment: TicketComment, ticket: Ticket
) -> None:
    for row in build_for_comment(comment, ticket):
        db.add(row)
    # Flushed/committed by the caller — same transaction as the comment.


def build_for_status_change(
    ticket: Ticket, actor_id: int, to_status: TicketStatus
) -> list[Notification]:
    """Unsaved Notification rows for a status change (feature 009, research
    D5) — the participant rule of `recipients_for_comment` applied to the
    acting user: actor is the assignee → the creator; actor is the creator
    → the assignee; never the actor themself, never leaders/admins; an
    unassigned ticket changed by its creator notifies nobody."""
    if actor_id == ticket.created_by:
        recipient_ids = (
            [ticket.assigned_to] if ticket.assigned_to is not None else []
        )
    else:
        recipient_ids = [ticket.created_by]
    return [
        Notification(
            recipient_id=recipient_id,
            type=NotificationType.status_changed,
            message=(
                f"Ticket #{ticket.id} status changed to {to_status.value}"
            ),
            ticket_id=ticket.id,
            comment_id=None,
            is_read=False,
        )
        for recipient_id in recipient_ids
    ]


async def create_for_status_change(
    db: AsyncSession, ticket: Ticket, actor_id: int, to_status: TicketStatus
) -> None:
    for row in build_for_status_change(ticket, actor_id, to_status):
        db.add(row)
    # Flushed/committed by the caller — same transaction as the status write.


async def list_for_user(
    db: AsyncSession, user: User
) -> tuple[list[Notification], int]:
    stmt = (
        select(Notification)
        .where(Notification.recipient_id == user.id)
        .options(selectinload(Notification.ticket))
        .order_by(Notification.created_at.desc(), Notification.id.desc())
    )
    result = await db.execute(stmt)
    items = list(result.scalars().all())
    unread = await unread_count(db, user)
    return items, unread


async def unread_count(db: AsyncSession, user: User) -> int:
    result = await db.execute(
        select(func.count())
        .select_from(Notification)
        .where(
            Notification.recipient_id == user.id,
            Notification.is_read.is_(False),
        )
    )
    return int(result.scalar_one())


async def mark_read(db: AsyncSession, user: User, notification_id: int) -> Notification:
    result = await db.execute(
        select(Notification).where(Notification.id == notification_id)
    )
    notification = result.scalar_one_or_none()
    if notification is None or notification.recipient_id != user.id:
        # Indistinguishable 404 — never reveal another user's notifications.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )
    notification.is_read = True
    await db.commit()
    await db.refresh(notification)
    return notification


async def mark_all_read(db: AsyncSession, user: User) -> int:
    """Flip every unread notification of `user` to read in a single bulk
    UPDATE (feature 012, research D3) — one round trip regardless of row
    count. The `recipient_id` filter IS the authorization boundary: no other
    user's row is ever matched. Idempotent: zero unread rows → 0 changes."""
    result = await db.execute(
        update(Notification)
        .where(
            Notification.recipient_id == user.id,
            Notification.is_read.is_(False),
        )
        .values(is_read=True)
    )
    await db.commit()
    cursor_result = cast(CursorResult[Any], result)
    return int(cursor_result.rowcount or 0)
