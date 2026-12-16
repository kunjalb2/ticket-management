"""Triage suggestion service (feature 015, research D2/D3/D7).

Suggest-only: `suggest_triage` performs zero writes — it fetches the active
category names server-side, calls the adapter, and resolves/validates the
draft's parts against real data. Every AI-side failure maps to a typed
no-suggestion outcome; the function NEVER raises (FR-007).

`record_outcome` writes the immutable audit row (FR-009) in its own
transaction AFTER ticket creation has committed; any failure degrades to an
unrecorded suggestion with a server-side log and never affects the ticket
(FR-011). Insert-only: no update/delete functions exist (research D10).

`get_insights` aggregates the audit trail for leaders with
`ticket_service.apply_scope` as the visibility base (research D8)."""

import logging
from collections import Counter

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.category import Category
from app.models.ticket import Ticket, TicketPriority
from app.models.triage_suggestion_outcome import TriageSuggestionOutcome
from app.models.user import User
from app.schemas.triage import (
    TriageCategoryOverride,
    TriageCategoryRef,
    TriageInsights,
    TriageNoSuggestionReason,
    TriageSuggestionContext,
    TriageSuggestionDraft,
    TriageSuggestionResult,
)
from app.services import openai_client_adapter
from app.services import ticket_service
from app.services.openai_client_adapter import (
    AiInvalidResponse,
    AiTimeout,
    AiUnavailable,
)

logger = logging.getLogger(__name__)

# Descriptions shorter than this are declined before any AI call (research D3).
MIN_DESCRIPTION_LENGTH = 20


def _no_suggestion(reason: TriageNoSuggestionReason) -> TriageSuggestionResult:
    return TriageSuggestionResult(status="no_suggestion", reason=reason)


def _normalize(name: str) -> str:
    """Case- and whitespace-insensitive key: trim + collapse internal
    whitespace runs + casefold (research D7 — explicit and unit-testable,
    independent of DB collation)."""
    return " ".join(name.split()).casefold()


async def suggest_triage(
    db: AsyncSession, description: str
) -> TriageSuggestionResult:
    """Typed outcome union — always a result, never an exception (FR-007)."""
    trimmed = description.strip()
    if len(trimmed) < MIN_DESCRIPTION_LENGTH:
        return _no_suggestion("insufficient_input")

    settings = get_settings()
    if not settings.openai_api_key:
        return _no_suggestion("misconfigured")

    categories = list(
        (
            await db.execute(select(Category).where(Category.is_active.is_(True)))
        )
        .scalars()
        .all()
    )
    try:
        draft = await openai_client_adapter.triage_suggest(
            trimmed, [c.name for c in categories]
        )
    except AiTimeout:
        return _no_suggestion("timeout")
    except AiUnavailable:
        return _no_suggestion("unavailable")
    except AiInvalidResponse:
        return _no_suggestion("invalid_response")

    return _resolve_draft(draft, categories)


def _resolve_draft(
    draft: TriageSuggestionDraft, categories: list[Category]
) -> TriageSuggestionResult:
    """Match/validate each part independently; drop invalid parts (research
    D7). The strip never renders an invented name (FR-003) or an
    out-of-scale priority."""
    category: Category | None = None
    if draft.category:
        key = _normalize(draft.category)
        category = next(
            (c for c in categories if _normalize(c.name) == key), None
        )

    priority: TicketPriority | None = None
    if draft.priority:
        try:
            priority = TicketPriority(draft.priority.strip().casefold())
        except ValueError:
            priority = None  # outside the known scale — dropped

    summary = draft.summary.strip() if draft.summary else None
    rationale = draft.rationale.strip() if draft.rationale else None

    if category is None and priority is None and summary is None and rationale is None:
        # Every part dropped/absent: the reason reflects why (research D7).
        proposed = bool(draft.category and draft.category.strip())
        reason: TriageNoSuggestionReason = (
            "no_matching_category" if proposed else "invalid_response"
        )
        return _no_suggestion(reason)

    return TriageSuggestionResult(
        status="suggestion",
        category=(
            TriageCategoryRef(id=category.id, name=category.name)
            if category
            else None
        ),
        priority=priority,
        summary=summary,
        rationale=rationale,
    )


# --- Audit trail (US3, research D5/D6) ------------------------------------------------


def classify_outcome(
    outcome: TriageSuggestionOutcome, ticket: Ticket
) -> str:
    """Derived classification (data-model.md, research D6 — computed, never
    stored): applied / overridden / unused."""
    if not outcome.applied:
        return "unused"
    if outcome.suggested_category_id == ticket.category_id:
        return "applied"
    return "overridden"


async def record_outcome(
    db: AsyncSession, ticket: Ticket, context: TriageSuggestionContext
) -> None:
    """Best-effort immutable audit row (FR-009/FR-011, research D5).

    Called AFTER `create_ticket` has committed; the insert runs in its own
    transaction so a failure rolls back the outcome attempt only — the
    ticket and the 201 response are unaffected. Final submitted values are
    read from the ticket, never from the client context. Any exception is
    logged server-side and swallowed."""
    try:
        # Own transaction (research D5): the savepoint keeps the outcome
        # insert atomic, and any failure below rolls back only this attempt.
        async with db.begin_nested():
            db.add(
                TriageSuggestionOutcome(
                    ticket_id=ticket.id,
                    applied=context.applied,
                    suggested_category_id=context.category_id,
                    suggested_category_name=context.category_name,
                    suggested_priority=context.priority,
                    suggested_summary=context.summary,
                    suggested_rationale=context.rationale,
                    model=get_settings().openai_model or None,
                )
            )
        await db.commit()
    except Exception:
        logger.exception(
            "Failed to record triage suggestion outcome for ticket %s",
            ticket.id,
        )


async def get_insights(db: AsyncSession, viewer: User) -> TriageInsights:
    """Leader-scoped accuracy aggregates (US4, research D8). The visibility
    base is exactly the shared ticket scope (`apply_scope` — the
    dashboard_service precedent): Support Leaders and Super Admins see all
    outcomes, other leaders see their led teams' tickets. Classification
    and the override breakdown are computed from the immutable rows."""
    stmt = await ticket_service.apply_scope(db, select(Ticket), viewer)
    stmt = stmt.join(
        TriageSuggestionOutcome,
        TriageSuggestionOutcome.ticket_id == Ticket.id,
    )
    tickets = list((await db.execute(stmt)).scalars().unique().all())

    applied = overridden = unused = 0
    override_pairs: Counter[tuple[int, str | None, int]] = Counter()
    live_names: dict[int, str] = {}
    for ticket in tickets:
        outcome = ticket.triage_outcome
        if outcome is None:  # pragma: no cover — the join guarantees it
            continue
        verdict = classify_outcome(outcome, ticket)
        if verdict == "applied":
            applied += 1
        elif verdict == "overridden":
            overridden += 1
            if outcome.suggested_category_id is not None:
                override_pairs[
                    (
                        outcome.suggested_category_id,
                        outcome.suggested_category_name,
                        ticket.category_id,
                    )
                ] += 1
                live_names[ticket.category_id] = ticket.category.name
        else:
            unused += 1

    category_overrides = sorted(
        (
            TriageCategoryOverride(
                from_category_id=from_id,
                from_category_name=from_name,
                to_category_id=to_id,
                to_category_name=live_names[to_id],
                count=count,
            )
            for (from_id, from_name, to_id), count in override_pairs.items()
        ),
        key=lambda o: o.count,
        reverse=True,
    )
    return TriageInsights(
        total=applied + overridden + unused,
        applied=applied,
        overridden=overridden,
        unused=unused,
        category_overrides=category_overrides,
    )
