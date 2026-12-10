"""Ticket Assistant endpoints (contracts/assistant-api.md, feature 013).

Thin router: dependency wiring and status codes only — the turn pipeline,
rate limit, and degradation live in `assistant_service`. Every route is
strictly caller-scoped by construction: no user parameter exists (FR-009a).
"""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db_session
from app.models.assistant import AssistantPendingAction
from app.models.user import User
from app.schemas.assistant import (
    AssistantMessageCreate,
    AssistantMessageOut,
    AssistantThreadResponse,
    AssistantTurnResponse,
    CommentPendingActionResponse,
    TicketPendingActionResponse,
)
from app.services import assistant_service

router = APIRouter(prefix="/api/assistant", tags=["assistant"])

db_dep = Depends(get_db_session)
current_user = Depends(get_current_user)


def _pending_action_response(
    action: AssistantPendingAction | None,
) -> TicketPendingActionResponse | CommentPendingActionResponse | None:
    """Map a pending action row to its typed response (discriminated
    union on `kind` — contracts/assistant-api.md)."""
    from app.models.assistant import AssistantActionKind

    if action is None:
        return None
    if action.kind == AssistantActionKind.create_ticket:
        return TicketPendingActionResponse.model_validate(
            {"kind": "create_ticket", "payload": action.payload}
        )
    return CommentPendingActionResponse.model_validate(
        {"kind": "add_comment", "payload": action.payload}
    )


@router.get("/messages")
async def get_thread(
    db: AsyncSession = db_dep,
    current_user: User = current_user,
) -> AssistantThreadResponse:
    messages = await assistant_service.get_thread(db, current_user)
    return AssistantThreadResponse(
        messages=[AssistantMessageOut.model_validate(m) for m in messages],
        pending_action=_pending_action_response(
            await assistant_service.get_pending_action(db, current_user)
        ),
    )


@router.post("/messages", status_code=status.HTTP_201_CREATED)
async def send_message(
    data: AssistantMessageCreate,
    db: AsyncSession = db_dep,
    current_user: User = current_user,
) -> AssistantTurnResponse:
    try:
        turn = await assistant_service.send_message(db, current_user, data.content)
    except assistant_service.AssistantRateLimited as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)
        ) from exc
    except assistant_service.AssistantUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    return AssistantTurnResponse(
        user_message=AssistantMessageOut.model_validate(turn.user_message),
        assistant_message=AssistantMessageOut.model_validate(
            turn.assistant_message
        ),
        pending_action=_pending_action_response(turn.pending_action),
    )


@router.delete("/messages", status_code=status.HTTP_204_NO_CONTENT)
async def new_conversation(
    db: AsyncSession = db_dep,
    current_user: User = current_user,
) -> Response:
    await assistant_service.new_conversation(db, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
