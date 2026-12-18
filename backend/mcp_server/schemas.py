"""Typed tool I/O models (contracts/tools.md, data-model.md).

Every tool returns ONE typed result model whose common envelope is
`status` + `error_detail` — failures are structured values on the same
model, never raised exceptions crossing the protocol. Enums are imported
from `app.models.ticket` — never restated (Constitution II).
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.models.ticket import TicketPriority, TicketStatus

OutcomeStatus = Literal[
    "ok", "not_found", "invalid_input", "denied", "unavailable", "error"
]


class ToolOutcome(BaseModel):
    """Common envelope for every tool result."""

    status: OutcomeStatus
    error_detail: str | None = None


# --- get_ticket ----------------------------------------------------------------


class TicketSummary(BaseModel):
    id: int
    status: TicketStatus
    priority: TicketPriority
    description: str
    created_at: datetime | None = None
    awaiting_response: bool
    creator: str
    assignee: str | None = None


class CommentItem(BaseModel):
    author: str
    content: str
    is_question: bool
    created_at: datetime | None = None


class HistoryItem(BaseModel):
    event_type: str
    actor: str | None = None
    from_status: TicketStatus | None = None
    to_status: TicketStatus | None = None
    created_at: datetime | None = None


class GetTicketResult(ToolOutcome):
    ticket: TicketSummary | None = None
    comments: list[CommentItem] = []
    history: list[HistoryItem] = []


# --- search_tickets ------------------------------------------------------------


class SearchResultItem(BaseModel):
    id: int
    status: TicketStatus
    priority: TicketPriority
    creator: str
    assignee: str | None = None
    created_at: datetime | None = None
    description_excerpt: str


class SearchTicketsResult(ToolOutcome):
    results: list[SearchResultItem] = []
    total_visible_matches: int = 0
    truncated: bool = False


# --- team_workload -------------------------------------------------------------


class AssigneeLoad(BaseModel):
    display_name: str
    counts: dict[TicketStatus, int]
    total: int


class StaleTicketItem(BaseModel):
    id: int
    priority: TicketPriority
    status: TicketStatus
    assignee: str | None = None
    last_activity_at: datetime
    stale_days: int


class TeamWorkloadResult(ToolOutcome):
    per_assignee: list[AssigneeLoad] = []
    stale: list[StaleTicketItem] = []


# --- create_ticket -------------------------------------------------------------


class CreateTicketResult(ToolOutcome):
    ticket_id: int | None = None
    initial_status: TicketStatus | None = None
