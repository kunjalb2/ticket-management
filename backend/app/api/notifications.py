"""Notification endpoints (contracts/api.md, feature 008).

Recipient-scoped by construction — every function receives the authenticated
user, and no route exposes another user's notifications.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db_session
from app.models.user import User
from app.schemas.notification import (
    MarkAllReadOut,
    NotificationListOut,
    NotificationOut,
    UnreadCountOut,
)
from app.services import notification_service

router = APIRouter(prefix="/api/notifications", tags=["notifications"])

db_dep = Depends(get_db_session)
current_user = Depends(get_current_user)


@router.get("")
async def list_notifications(
    db: AsyncSession = db_dep,
    current_user: User = current_user,
) -> NotificationListOut:
    items, unread = await notification_service.list_for_user(db, current_user)
    return NotificationListOut(
        items=[NotificationOut.model_validate(n) for n in items],
        unread_count=unread,
    )


@router.get("/unread-count")
async def get_unread_count(
    db: AsyncSession = db_dep,
    current_user: User = current_user,
) -> UnreadCountOut:
    return UnreadCountOut(
        unread_count=await notification_service.unread_count(db, current_user)
    )


@router.post("/read-all")
async def mark_all_notifications_read(
    db: AsyncSession = db_dep,
    current_user: User = current_user,
) -> MarkAllReadOut:
    """Bulk mark-read (feature 012): any authenticated user, no role gate —
    every user owns their own notifications."""
    marked = await notification_service.mark_all_read(db, current_user)
    return MarkAllReadOut(marked_count=marked, unread_count=0)


@router.post("/{notification_id}/read")
async def mark_notification_read(
    notification_id: int,
    db: AsyncSession = db_dep,
    current_user: User = current_user,
) -> NotificationOut:
    return NotificationOut.model_validate(
        await notification_service.mark_read(db, current_user, notification_id)
    )
