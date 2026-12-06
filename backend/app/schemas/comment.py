"""Pydantic v2 schemas for ticket comments (contracts/api.md, feature 008).

Trim/non-blank at the edge so no stored body carries surrounding whitespace
and no empty comment is persisted (FR-007/FR-008) — same pattern as
TicketCreate in schemas/ticket.py.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.ticket import ActorSummary


class CommentCreate(BaseModel):
    body: str = Field(min_length=1, max_length=5000)
    is_question: bool = False

    @field_validator("body")
    @classmethod
    def _trim_body(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("body must not be blank")
        return trimmed


class CommentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    body: str
    is_question: bool
    author: ActorSummary
    created_at: datetime
