"""Pydantic v2 schemas for notifications (contracts/api.md, feature 008)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.notification import NotificationType


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: NotificationType
    message: str
    ticket_id: int
    comment_id: int | None
    is_read: bool
    created_at: datetime


class NotificationListOut(BaseModel):
    items: list[NotificationOut]
    unread_count: int


class UnreadCountOut(BaseModel):
    unread_count: int


class MarkAllReadOut(BaseModel):
    """Response for POST /read-all (feature 012, contracts/api.md).

    `unread_count` is always 0 on success but returned so the payload is
    self-describing (consistent with GET /unread-count)."""

    marked_count: int
    unread_count: int
