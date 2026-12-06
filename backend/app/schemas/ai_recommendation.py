"""AI recommendation schemas — feature 004 (data-model.md).

`RecommendationResponse` is the AI's structured output contract: it is sent
to the model as a strict JSON schema via the SDK's `chat.completions.parse`
and every constraint below (confidence bounds, reasoning length,
alternatives cap) makes an unusable response mechanically detectable
(research D3). The `Detail` models are the typed payloads persisted in
`ticket_history.detail` (research D5).
"""

import enum

from pydantic import BaseModel, Field


class RankedMember(BaseModel):
    """One entry of the AI's ranked candidate list (data-model.md)."""

    member_id: int
    confidence: float = Field(ge=0, le=1)
    reason: str = Field(min_length=1, max_length=500)


class CandidateProfile(BaseModel):
    """One candidate as presented to the model (FR-001): identity, skills,
    experience, and bio. The id is what the model returns as
    `recommended_member_id` (research D3)."""

    member_id: int
    full_name: str
    skills: list[str]
    years_experience: int
    bio: str


class RecommendationResponse(BaseModel):
    """Strict structured-output schema sent to and parsed from the model."""

    recommended_member_id: int
    confidence: float = Field(ge=0, le=1)
    reasoning: str = Field(min_length=1, max_length=1500)
    ranked_alternatives: list[RankedMember] = Field(max_length=10)


class AiInputsSummary(BaseModel):
    """What the recommendation was based on (FR-007, research D5)."""

    category_name: str
    description_excerpt: str = Field(max_length=200)
    profiles_provided: int


class AiRecommendationDetail(BaseModel):
    """Persisted `detail` payload for an `ai_assigned` history entry."""

    model: str
    recommended_member_id: int
    confidence: float = Field(ge=0, le=1)
    reasoning: str = Field(min_length=1, max_length=1500)
    ranked_alternatives: list[RankedMember] = Field(max_length=10)
    inputs_summary: AiInputsSummary


class AiFallbackReason(str, enum.Enum):
    """Exhaustive FR-014 reason list (research D5/D8)."""

    disabled = "disabled"
    unavailable = "unavailable"
    timeout = "timeout"
    invalid_response = "invalid_response"
    no_active_members = "no_active_members"
    candidate_not_eligible = "candidate_not_eligible"
    rule_disqualified = "rule_disqualified"


class AiFallbackDetail(BaseModel):
    """Persisted `detail` payload for an `ai_fallback` history entry.

    `model` is set only when a call was actually attempted; `disabled` and
    `no_active_members` short-circuit before any call (data-model.md).
    """

    reason: AiFallbackReason
    model: str | None = None
