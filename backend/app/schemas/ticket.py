"""Pydantic v2 schemas for tickets (contracts/api.md, feature 003).

Descriptions are trimmed at the edge so no stored value carries surrounding
whitespace (FR-001/FR-002); enums come straight from the models — a single
source of truth shared with SQLAlchemy (Constitution II).
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.base import UserRole
from app.models.ticket import TicketPriority, TicketStatus
from app.models.ticket_history import HistoryEventType
from app.schemas.ai_recommendation import (
    AiFallbackDetail,
    AiRecommendationDetail,
)
from app.schemas.escalation import EvaluationLayer, RiskReason
from app.schemas.triage import TriageSuggestionContext


class TicketCreate(BaseModel):
    category_id: int
    description: str = Field(min_length=1, max_length=2000)
    priority: TicketPriority
    # Additive optional (feature 015, contracts/triage-api.md §2, research
    # D5) — present only when a suggestion strip was displayed for this form
    # session; absent/null behavior is byte-identical to pre-015 (US1-5).
    triage_suggestion: TriageSuggestionContext | None = None

    @field_validator("description")
    @classmethod
    def _trim_description(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("description must not be blank")
        return trimmed


class RejectRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)

    @field_validator("reason")
    @classmethod
    def _trim_reason(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        return trimmed or None


class AssignRequest(BaseModel):
    assignee_id: int


class StatusChangeRequest(BaseModel):
    to_status: TicketStatus
    # Additive (feature 009, research D4) — absent for every existing caller
    # (the detail view); "board" when the Kanban drag initiated the change.
    source: Literal["board"] | None = None


class CategorySummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    needs_approval: bool


class ActorSummary(BaseModel):
    """Creator/assignee/actor summary per contracts/api.md."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    role: UserRole


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category: CategorySummary
    description: str
    priority: TicketPriority
    status: TicketStatus
    # Read from the relationship attributes (`creator`/`assignee`) — the
    # model's `created_by`/`assigned_to` are the raw FK ints (contracts/api.md
    # keeps the user-summary shape under the FK names).
    created_by: ActorSummary = Field(validation_alias="creator")
    assigned_to: ActorSummary | None = Field(
        default=None, validation_alias="assignee"
    )
    rejection_reason: str | None
    created_at: datetime
    # Additive (feature 005, research D9) — sort key for "Last Updated";
    # the column already exists via TimestampMixin.
    updated_at: datetime
    # Additive (feature 008, research D1) — derived Q&A state: true while a
    # Question's expected respondent has not replied. Computed at the API
    # layer, never stored (contracts/api.md).
    awaiting_response: bool = False


class CommentedDetail(BaseModel):
    """Typed payload for `commented` history rows (feature 008, research D4)."""

    comment_id: int


class StatusChangeDetail(BaseModel):
    """Typed payload for board-sourced `status_changed` history rows
    (feature 009, research D4) — manual changes keep `detail = null`."""

    source: str


class EscalationRecommendationDetail(BaseModel):
    """The echoed recommendation inside a `priority_changed` detail
    (feature 016, research D8/D10) — recorded exactly as the human
    confirmed it (validated echo)."""

    risk_reason: RiskReason
    suggested_priority: TicketPriority
    evaluation_layer: EvaluationLayer
    model: str | None = None
    rationale: str | None = None


class PriorityChangeDetail(BaseModel):
    """Typed payload for `priority_changed` history rows (feature 016,
    research D8) — the governed escalation's full audit detail."""

    previous_priority: TicketPriority
    new_priority: TicketPriority
    recommendation: EscalationRecommendationDetail | None = None


class TicketHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_type: HistoryEventType
    # Null for AI events (ai_assigned/ai_fallback) — they have no human actor.
    actor: ActorSummary | None
    from_status: TicketStatus | None
    to_status: TicketStatus | None
    previous_assignee: ActorSummary | None
    new_assignee: ActorSummary | None
    reason: str | None
    # Typed payload: AI recommendation/fallback (feature 004, serialized only
    # for super_admin / the Support Team Leader — server-side filtering at the
    # API layer), a comment reference (feature 008, visible to all viewers),
    # or the board-method note (feature 009).
    detail: (
        AiRecommendationDetail
        | AiFallbackDetail
        | CommentedDetail
        | StatusChangeDetail
        | PriorityChangeDetail
        | None
    ) = None
    created_at: datetime
