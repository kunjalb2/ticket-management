"""Pydantic v2 schemas for escalation risk flags (feature 016,
contracts/escalation-api.md — the OpenAPI contract is normative).

Flags are derived at view time and never persisted; the write-side
requests are validated echoes of what the human confirmed (research D10).
Existing TicketStatus/TicketPriority schema enums are reused — never
redefined here."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.models.ticket import TicketPriority, TicketStatus

RiskReason = Literal["staleness", "unanswered_question"]
EvaluationLayer = Literal["ai_enriched", "rule_based"]
DegradationReason = Literal[
    "misconfigured", "unavailable", "timeout", "invalid_response"
]


class EscalationFlagOut(BaseModel):
    """One derived advisory flag (data-model.md) — a ticket appears at most
    once, with the primary (most severe) reason (research D6)."""

    ticket_id: int
    status: TicketStatus
    priority: TicketPriority
    risk_reason: RiskReason
    reason_text: str
    entered_status_at: datetime
    last_activity_at: datetime
    awaiting_response: bool
    suggested_priority: TicketPriority | None = None
    rationale: str | None = None
    evaluation_layer: EvaluationLayer


class EvaluationStatus(BaseModel):
    """The evaluation layer of this pass. `reason` is present only when the
    AI layer degraded (machine-readable, never rendered as an error —
    FR-011)."""

    layer: EvaluationLayer
    reason: DegradationReason | None = None


class EscalationSummaryOut(BaseModel):
    """Scoped escalation-activity counts (US4, FR-015) — active flags plus
    applied/dismissed records joined to the caller's scoped ticket set."""

    active: int
    applied: int
    dismissed: int


class EscalationFlagsOut(BaseModel):
    """GET /api/escalation-flags response — always HTTP 200 when authorized;
    AI-side degradation never becomes an HTTP error (FR-011/FR-012, D3)."""

    flags: list[EscalationFlagOut]
    summary: EscalationSummaryOut
    evaluation: EvaluationStatus


class EscalationApplyRequest(BaseModel):
    """Validated echo of the flag's recommendation (research D10) — the
    server re-validates everything against the locked ticket; the echo
    records exactly what the human confirmed (FR-005/FR-007)."""

    risk_reason: RiskReason
    suggested_priority: TicketPriority
    rationale: str | None = Field(default=None, max_length=500)
    evaluation_layer: EvaluationLayer
    model: str | None = Field(default=None, max_length=100)


class EscalationApplyOut(BaseModel):
    ticket_id: int
    previous_priority: TicketPriority
    new_priority: TicketPriority


class EscalationDismissRequest(BaseModel):
    """Fingerprint is computed SERVER-side from current data (D9/D10) — the
    client cannot forge suppression of a future occurrence."""

    risk_reason: RiskReason


class EscalationDismissOut(BaseModel):
    ticket_id: int
    risk_reason: RiskReason
