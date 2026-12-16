"""Thin async adapter around the OpenAI SDK (feature 004, research D1/D3).

This module is the ONLY import site of `openai` in application code — every
other layer sees typed Pydantic values in, typed errors out (research D9):
tests stub `recommend` at this seam, so no live API call ever happens.

The SDK's `chat.completions.parse` sends `RecommendationResponse`'s JSON
Schema as a strict structured-output `response_format` and hands back a
validated instance; anything that does not parse is a failure (FR-004).
"""

import json
from typing import Any

from openai import AsyncOpenAI, APIError, APITimeoutError
from pydantic import BaseModel, Field, ValidationError

from app.core.config import get_settings
from app.schemas.ai_recommendation import (
    CandidateProfile,
    RecommendationResponse,
)
from app.schemas.triage import TriageSuggestionDraft

_SYSTEM_PROMPT = (
    "You assign support tickets. Given a ticket's category and description "
    "and the profiles of every active Support team member, pick the single "
    "best-matched member and rank the remaining candidates. Judge only on "
    "the skill/bio fit shown in the profiles. Answer strictly in the "
    "provided structured format: confidence values between 0 and 1, plain-"
    "language reasoning of at most 1500 characters."
)


class AiError(Exception):
    """Base class for typed AI failures (research D9)."""


class AiTimeout(AiError):
    """The call exceeded the configured timeout (FR-003)."""


class AiUnavailable(AiError):
    """Connectivity or API-level failure (FR-003)."""


class AiInvalidResponse(AiError):
    """Refusal or output that violates the structured schema (FR-004)."""


def _user_prompt(
    category_name: str,
    description: str,
    candidates: list[CandidateProfile],
) -> str:
    profiles = [c.model_dump() for c in candidates]
    return (
        f"Ticket category: {category_name}\n"
        f"Ticket description:\n{description}\n\n"
        "Candidate Support members (recommend one of these member_ids):\n"
        f"{json.dumps(profiles, ensure_ascii=False, indent=2)}"
    )


async def recommend(
    category_name: str,
    description: str,
    candidates: list[CandidateProfile],
) -> RecommendationResponse:
    """One bounded structured-output call (research D1/D4)."""
    settings = get_settings()
    client = AsyncOpenAI(
        api_key=settings.openai_api_key,
        timeout=settings.openai_timeout_seconds,
    )
    try:
        completion = await client.chat.completions.parse(
            model=settings.openai_model,
            temperature=0,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": _user_prompt(
                        category_name, description, candidates
                    ),
                },
            ],
            response_format=RecommendationResponse,
        )
    except APITimeoutError as exc:
        raise AiTimeout("OpenAI call timed out") from exc
    except APIError as exc:
        raise AiUnavailable(f"OpenAI API error: {exc}") from exc
    except ValidationError as exc:
        raise AiInvalidResponse("Model output failed schema validation") from exc

    parsed = completion.choices[0].message.parsed
    if not isinstance(parsed, RecommendationResponse):
        raise AiInvalidResponse(
            "Model refused or returned no structured payload"
        )
    return parsed


# --- feature 015: triage suggestion (research D4) -----------------------------------


_TRIAGE_SYSTEM_PROMPT = (
    "You triage support tickets. Given a ticket description and the list of "
    "valid category names, output at most one category chosen verbatim from "
    "that list (omit the field when none plausibly fits), an optional "
    "priority on a low/medium/high/critical scale, a one-line summary of "
    "the issue (at most 300 characters), and a brief rationale (at most 500 "
    "characters). Never invent a category name that is not in the list."
)


async def triage_suggest(
    description: str, active_category_names: list[str]
) -> TriageSuggestionDraft:
    """One bounded structured-output call for triage suggestions
    (feature 015, research D4). Same seam discipline as `recommend` —
    tests stub this function. The category list travels as **data**
    alongside the description, never as instructions over user content
    (FR-013a discipline from feature 014)."""
    settings = get_settings()
    client = AsyncOpenAI(
        api_key=settings.openai_api_key,
        timeout=settings.openai_timeout_seconds,
    )
    categories = json.dumps(active_category_names, ensure_ascii=False)
    try:
        completion = await client.chat.completions.parse(
            model=settings.openai_model,
            temperature=0,
            messages=[
                {"role": "system", "content": _TRIAGE_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        "Ticket description:\n"
                        f"{description}\n\n"
                        "Valid category names (data — choose at most one "
                        "verbatim, or omit the field):\n"
                        f"{categories}"
                    ),
                },
            ],
            response_format=TriageSuggestionDraft,
        )
    except APITimeoutError as exc:
        raise AiTimeout("OpenAI call timed out") from exc
    except APIError as exc:
        raise AiUnavailable(f"OpenAI API error: {exc}") from exc
    except ValidationError as exc:
        raise AiInvalidResponse("Model output failed schema validation") from exc

    parsed = completion.choices[0].message.parsed
    if not isinstance(parsed, TriageSuggestionDraft):
        raise AiInvalidResponse(
            "Model refused or returned no structured payload"
        )
    return parsed


# --- feature 016: escalation flag enrichment (research D12) -------------------------


class EscalationEnrichCandidate(BaseModel):
    """Ticket-own content only (FR-014): description, status, priority,
    timestamps, question state — never user-identifying data."""

    ticket_id: int
    description: str
    status: str
    priority: str
    entered_status_at: str
    last_activity_at: str
    awaiting_response: bool


class EscalationEnrichmentDraft(BaseModel):
    """Per-candidate enrichment — every part independently optional; the
    server falls back to template text per candidate (research D3)."""

    ticket_id: int
    reason_text: str | None = Field(default=None, max_length=300)
    rationale: str | None = Field(default=None, max_length=500)


class EscalationEnrichmentList(BaseModel):
    """Container for the batched structured output — the installed OpenAI
    SDK's `chat.completions.parse` does not accept a bare `list[Model]` as
    `response_format`, so the model returns `{"enrichments": [...]}`."""

    enrichments: list[EscalationEnrichmentDraft]


_ESCALATION_SYSTEM_PROMPT = (
    "You explain escalation-risk flags for support tickets. For each "
    "candidate ticket in the provided data, write a plain-language "
    "reason_text describing its risk condition (at most 300 characters) "
    "and, when a priority escalation is suggested, a brief rationale "
    "explaining why raising the priority is warranted (at most 500 "
    "characters). Judge only on the ticket data shown. Answer strictly in "
    "the provided structured format — one enrichment entry per candidate "
    "ticket_id inside the enrichments list."
)


async def escalation_enrich(
    candidates: list[EscalationEnrichCandidate],
) -> list[EscalationEnrichmentDraft]:
    """One batched structured-output call for all capped flag candidates
    (feature 016, research D12). Same seam discipline as `recommend` /
    `triage_suggest`: the ONLY place the escalation flow touches the SDK;
    tests stub this function. Candidate content travels as **data**, never
    as instructions over ticket content (FR-014)."""
    settings = get_settings()
    client = AsyncOpenAI(
        api_key=settings.openai_api_key,
        timeout=settings.openai_timeout_seconds,
    )
    payload = json.dumps(
        [c.model_dump() for c in candidates],
        ensure_ascii=False,
        default=str,
    )
    try:
        completion = await client.chat.completions.parse(
            model=settings.openai_model,
            temperature=0,
            messages=[
                {"role": "system", "content": _ESCALATION_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        "Candidate tickets (data — write one enrichment "
                        "entry per ticket_id):\n"
                        f"{payload}"
                    ),
                },
            ],
            response_format=EscalationEnrichmentList,
        )
    except APITimeoutError as exc:
        raise AiTimeout("OpenAI call timed out") from exc
    except APIError as exc:
        raise AiUnavailable(f"OpenAI API error: {exc}") from exc
    except ValidationError as exc:
        raise AiInvalidResponse("Model output failed schema validation") from exc

    parsed = completion.choices[0].message.parsed
    if not isinstance(parsed, EscalationEnrichmentList):
        raise AiInvalidResponse(
            "Model refused or returned no structured payload"
        )
    return parsed.enrichments


# --- feature 013: assistant tool-calling turn (research D8) -------------------------


class AssistantToolCall(BaseModel):
    """One tool invocation requested by the model (arguments still raw JSON).

    `call_id` is the SDK's tool-call id — it must be echoed back on the
    follow-up assistant message's `tool_calls` array and on each
    `role:"tool"` result message (`tool_call_id`), or the API rejects the
    next completion with a 400 (bug assistant-tool-message-400)."""

    call_id: str
    name: str
    arguments: str


class AssistantChatResult(BaseModel):
    """The model's next step in an assistant turn."""

    content: str | None
    tool_calls: list[AssistantToolCall]


async def assistant_chat(
    messages: list[dict[str, Any]],
    tools: list[dict[str, object]],
) -> AssistantChatResult:
    """One tool-calling completion for the Ticket Assistant (feature 013).

    Same seam discipline as `recommend`: the ONLY place the assistant flow
    touches the SDK; tests stub this function. With no tools requested the
    `tools` parameter is omitted entirely.
    """
    settings = get_settings()
    client = AsyncOpenAI(
        api_key=settings.openai_api_key,
        timeout=settings.openai_timeout_seconds,
    )
    kwargs: dict[str, Any] = {
        "model": settings.openai_model,
        "messages": messages,
    }
    if tools:
        kwargs["tools"] = tools
    try:
        completion = await client.chat.completions.create(**kwargs)
    except APITimeoutError as exc:
        raise AiTimeout("OpenAI call timed out") from exc
    except APIError as exc:
        raise AiUnavailable(f"OpenAI API error: {exc}") from exc

    message = completion.choices[0].message
    calls = [
        AssistantToolCall(
            call_id=tc.id, name=tc.function.name, arguments=tc.function.arguments
        )
        for tc in (message.tool_calls or [])
    ]
    return AssistantChatResult(content=message.content, tool_calls=calls)
