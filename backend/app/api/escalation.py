"""Escalation risk flag endpoints (feature 016, contracts/escalation-api.md).

Thin handlers only: detection/degradation logic lives in
`escalation_service`; the priority mutation goes through the governed
`ticket_service.change_priority` path. The role gate is `require_role`
(FR-008) — never an inline role check. The flags read is ALWAYS 200 when
authorized: AI-side degradation is a typed outcome, never an HTTP error
(FR-011)."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import (
    get_current_user,
    get_db_session,
    require_role,
)
from app.models.base import UserRole
from app.models.escalation import RiskReason
from app.models.user import User
from app.schemas.escalation import (
    EscalationApplyOut,
    EscalationApplyRequest,
    EscalationDismissOut,
    EscalationDismissRequest,
    EscalationFlagsOut,
)
from app.services import escalation_service

router = APIRouter(prefix="/api/escalation-flags", tags=["escalation"])

db_dep = Depends(get_db_session)
current_user = Depends(get_current_user)
leader_or_admin = Depends(require_role(UserRole.team_leader, UserRole.super_admin))


@router.get("", response_model=EscalationFlagsOut, response_model_exclude_none=True)
async def list_escalation_flags(
    db: AsyncSession = db_dep,
    current_user: User = leader_or_admin,
) -> EscalationFlagsOut:
    """Scoped at-risk flags + summary (US1/US4). Always HTTP 200 when
    authorized — degradation is `evaluation.layer="rule_based"` + a
    machine-readable reason, never an error (FR-011/FR-012)."""
    return await escalation_service.list_flags(db, current_user)


@router.post("/{ticket_id}/escalate", response_model=EscalationApplyOut)
async def apply_escalation(
    ticket_id: int,
    data: EscalationApplyRequest,
    db: AsyncSession = db_dep,
    current_user: User = leader_or_admin,
) -> EscalationApplyOut:
    """Apply a confirmed priority escalation through the governed path
    (US2, D8/D10) — the echo records exactly what the human confirmed."""
    return await escalation_service.apply_escalation(
        db, current_user, ticket_id, data
    )


@router.post("/{ticket_id}/dismiss", response_model=EscalationDismissOut)
async def dismiss_flag(
    ticket_id: int,
    data: EscalationDismissRequest,
    db: AsyncSession = db_dep,
    current_user: User = leader_or_admin,
) -> EscalationDismissOut:
    """Record a dismissal against the flag's current occurrence (US3) —
    the fingerprint is computed server-side (D9/D10)."""
    return await escalation_service.dismiss_flag(
        db, current_user, ticket_id, RiskReason(data.risk_reason)
    )
