"""Dashboard payload schemas — contracts/api.md (feature 005).

One role-discriminated `Dashboard` object: sections absent for the
caller's role/team are `null`. Every section is a read-time aggregation —
nothing here is persisted (data-model.md).
"""

from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, model_validator

from app.models.ticket import TicketStatus
from app.models.ticket_history import HistoryEventType
from app.schemas.ticket import ActorSummary, TicketOut


class StatusCounts(BaseModel):
    """Per-status counts over some scoped ticket set; `total` is their sum."""

    open: int = 0
    pending_approval: int = 0
    in_progress: int = 0
    on_hold: int = 0
    done: int = 0
    rejected: int = 0
    total: int = 0

    @model_validator(mode="after")
    def _total_is_sum(self) -> Self:
        per_status = (
            self.open
            + self.pending_approval
            + self.in_progress
            + self.on_hold
            + self.done
            + self.rejected
        )
        if self.total != per_status:
            raise ValueError(
                f"total ({self.total}) must equal the sum of the six "
                f"statuses ({per_status})"
            )
        return self


class TeamSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class TeamStat(BaseModel):
    """One team's volume + status distribution (super_admin report)."""

    team: TeamSummary
    status_counts: StatusCounts


class MemberWorkload(BaseModel):
    """Per Support-member workload/performance row (super_admin report)."""

    member: ActorSummary
    assigned_open: int
    completed: int
    # Null when the member has zero completed tickets.
    avg_completion_hours: float | None


class SuperAdminDashboard(BaseModel):
    status_counts: StatusCounts
    pending_approvals: int
    # One row per team — teams with zero tickets appear with zeros.
    team_stats: list[TeamStat]
    member_workload: list[MemberWorkload]


class DecisionHistoryItem(BaseModel):
    ticket_id: int
    decision: Literal["approved", "rejected"]
    reason: str | None
    decided_at: datetime


class TeamLeaderDashboard(BaseModel):
    team_status_overview: StatusCounts
    raised_count: int
    # The leader-scoped pending_approval tickets, newest first.
    pending_queue: list[TicketOut]
    decision_history: list[DecisionHistoryItem]


class ActivityFeedItem(BaseModel):
    """One event on a raised ticket — the AI `detail` payload is NEVER
    included here (003 FR-016/FR-017 govern detail visibility)."""

    ticket_id: int
    event_type: HistoryEventType
    actor: ActorSummary | None
    from_status: TicketStatus | None
    to_status: TicketStatus | None
    created_at: datetime


class TeamMemberDashboard(BaseModel):
    my_tickets: list[TicketOut]
    status_counts: StatusCounts
    awaiting_response_count: int
    recent_activity: list[ActivityFeedItem]


class PriorityBreakdown(BaseModel):
    """Priority-wise counts over the caller's workable assigned tickets."""

    low: int = 0
    medium: int = 0
    high: int = 0
    critical: int = 0


class SupportMemberDashboard(BaseModel):
    # `open` doubles as the spec's "new/pending" group (assigned, not started).
    assigned_by_status: StatusCounts
    assigned_by_priority: PriorityBreakdown


class Dashboard(BaseModel):
    """Role-shaped payload; exactly the sections the caller's role/team
    grants are non-null (presence matrix in contracts/api.md)."""

    super_admin: SuperAdminDashboard | None = None
    team_leader: TeamLeaderDashboard | None = None
    team_member: TeamMemberDashboard | None = None
    support_member: SupportMemberDashboard | None = None
