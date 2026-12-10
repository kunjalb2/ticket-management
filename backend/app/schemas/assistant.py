"""Pydantic v2 schemas for the Ticket Assistant (contracts/assistant-api.md).

These models define the OpenAPI contract for the three assistant endpoints.
The pending-action payloads re-use the same field rules as the equivalent UI
schemas so a chat-drafted ticket/comment can never validate more loosely
than the form it replaces (FR-016).
"""

from datetime import datetime
from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.ticket import TicketPriority


class AssistantMessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=8000)

    @field_validator("content")
    @classmethod
    def _trim_content(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("content must not be blank")
        return trimmed


class AssistantMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    content: str
    created_at: datetime


class TicketDraftPayload(BaseModel):
    """Draft for a pending ticket creation — same fields/rules as
    TicketCreate (tickets carry description + category + priority; there is
    no separate title field in this domain)."""

    description: str = Field(min_length=1, max_length=2000)
    category_id: int
    priority: TicketPriority


class CommentDraftPayload(BaseModel):
    """Draft for a pending ticket comment — same rules as CommentCreate."""

    ticket_id: int
    body: str = Field(min_length=1, max_length=5000)
    is_question: bool = False

    @field_validator("body")
    @classmethod
    def _trim_body(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("body must not be blank")
        return trimmed


# Pending-action responses use a discriminated union on `kind` so the
# OpenAPI schema (and therefore the generated frontend types) capture the
# exact draft fields for each kind (contracts/assistant-api.md).


class TicketPendingActionResponse(BaseModel):
    kind: Literal["create_ticket"] = "create_ticket"
    payload: TicketDraftPayload


class CommentPendingActionResponse(BaseModel):
    kind: Literal["add_comment"] = "add_comment"
    payload: CommentDraftPayload


AnyPendingActionResponse = Annotated[
    Union[TicketPendingActionResponse, CommentPendingActionResponse],
    Field(discriminator="kind"),
]


class AssistantThreadResponse(BaseModel):
    messages: list[AssistantMessageOut]
    pending_action: AnyPendingActionResponse | None = None


class AssistantTurnResponse(BaseModel):
    user_message: AssistantMessageOut
    assistant_message: AssistantMessageOut
    pending_action: AnyPendingActionResponse | None = None
