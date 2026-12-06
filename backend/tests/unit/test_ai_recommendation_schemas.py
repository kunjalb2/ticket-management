"""Unit tests for the AI recommendation schemas (feature 004, data-model.md).

Constraint strings in the assertions mirror data-model.md verbatim:
confidence "float, ge=0, le=1"; reasoning "1–1500 chars";
ranked_alternatives "0–10 entries".
"""

from contextlib import suppress

import pytest
from pydantic import ValidationError

from app.schemas.ai_recommendation import (
    AiFallbackDetail,
    AiFallbackReason,
    AiInputsSummary,
    AiRecommendationDetail,
    RankedMember,
    RecommendationResponse,
)


def valid_recommendation_payload() -> dict:
    return {
        "recommended_member_id": 9,
        "confidence": 0.87,
        "reasoning": "Sam's profile lists MySQL and performance troubleshooting.",
        "ranked_alternatives": [
            {
                "member_id": 11,
                "confidence": 0.41,
                "reason": "General backend skills but no database specialization.",
            }
        ],
    }


class TestRecommendationResponse:
    def test_valid_payload_parses(self) -> None:
        parsed = RecommendationResponse.model_validate(
            valid_recommendation_payload()
        )
        assert parsed.recommended_member_id == 9
        assert parsed.confidence == pytest.approx(0.87)
        assert parsed.reasoning.startswith("Sam's profile")
        assert len(parsed.ranked_alternatives) == 1
        assert parsed.ranked_alternatives[0].member_id == 11

    def test_empty_alternatives_allowed(self) -> None:
        payload = valid_recommendation_payload() | {"ranked_alternatives": []}
        parsed = RecommendationResponse.model_validate(payload)
        assert parsed.ranked_alternatives == []

    def test_confidence_above_one_rejected(self) -> None:
        payload = valid_recommendation_payload() | {"confidence": 1.5}
        with pytest.raises(ValidationError):
            RecommendationResponse.model_validate(payload)

    def test_confidence_negative_rejected(self) -> None:
        payload = valid_recommendation_payload() | {"confidence": -0.1}
        with pytest.raises(ValidationError):
            RecommendationResponse.model_validate(payload)

    def test_confidence_bounds_inclusive(self) -> None:
        for edge in (0.0, 1.0):
            payload = valid_recommendation_payload() | {"confidence": edge}
            assert (
                RecommendationResponse.model_validate(payload).confidence
                == edge
            )

    def test_empty_reasoning_rejected(self) -> None:
        payload = valid_recommendation_payload() | {"reasoning": ""}
        with pytest.raises(ValidationError):
            RecommendationResponse.model_validate(payload)

    def test_reasoning_over_1500_rejected(self) -> None:
        payload = valid_recommendation_payload() | {"reasoning": "x" * 1501}
        with pytest.raises(ValidationError):
            RecommendationResponse.model_validate(payload)

    def test_reasoning_at_1500_ok(self) -> None:
        payload = valid_recommendation_payload() | {"reasoning": "x" * 1500}
        assert (
            len(RecommendationResponse.model_validate(payload).reasoning)
            == 1500
        )

    def test_more_than_ten_alternatives_rejected(self) -> None:
        alt = {"member_id": 1, "confidence": 0.5, "reason": "ok"}
        payload = valid_recommendation_payload() | {
            "ranked_alternatives": [alt] * 11
        }
        with pytest.raises(ValidationError):
            RecommendationResponse.model_validate(payload)

    def test_alternative_reason_over_500_rejected(self) -> None:
        alt = {"member_id": 1, "confidence": 0.5, "reason": "x" * 501}
        payload = valid_recommendation_payload() | {"ranked_alternatives": [alt]}
        with pytest.raises(ValidationError):
            RecommendationResponse.model_validate(payload)


class TestAiFallbackReason:
    def test_every_documented_value_exists(self) -> None:
        expected = {
            "disabled",
            "unavailable",
            "timeout",
            "invalid_response",
            "no_active_members",
            "candidate_not_eligible",
            "rule_disqualified",
        }
        assert {r.value for r in AiFallbackReason} == expected

    def test_unknown_reason_rejected(self) -> None:
        with pytest.raises(ValidationError):
            AiFallbackDetail.model_validate({"reason": "aliens"})


class TestAiFallbackDetail:
    def test_accepts_every_reason_value(self) -> None:
        for reason in AiFallbackReason:
            detail = AiFallbackDetail.model_validate({"reason": reason.value})
            assert detail.reason is reason
            # No call attempted → model unknown.
            assert detail.model is None

    def test_model_set_when_known(self) -> None:
        detail = AiFallbackDetail.model_validate(
            {"reason": "timeout", "model": "gpt-4.1-mini"}
        )
        assert detail.model == "gpt-4.1-mini"


class TestAiRecommendationDetail:
    def test_full_detail_parses(self) -> None:
        detail = AiRecommendationDetail.model_validate(
            {
                "model": "gpt-4.1-mini",
                "recommended_member_id": 9,
                "confidence": 0.87,
                "reasoning": "Database depth.",
                "ranked_alternatives": valid_recommendation_payload()[
                    "ranked_alternatives"
                ],
                "inputs_summary": {
                    "category_name": "Bug",
                    "description_excerpt": "Login fails after password reset",
                    "profiles_provided": 4,
                },
            }
        )
        assert detail.model == "gpt-4.1-mini"
        assert detail.inputs_summary.profiles_provided == 4

    def test_inputs_summary_excerpt_capped_at_200(self) -> None:
        with suppress(ValidationError):
            AiInputsSummary.model_validate(
                {
                    "category_name": "Bug",
                    "description_excerpt": "x" * 201,
                    "profiles_provided": 1,
                }
            )
            pytest.fail("excerpt over 200 chars must be rejected")


def test_ranked_member_constraints() -> None:
    assert RankedMember.model_validate(
        {"member_id": 1, "confidence": 0.5, "reason": "ok"}
    ).member_id == 1
    with pytest.raises(ValidationError):
        RankedMember.model_validate(
            {"member_id": 1, "confidence": 2.0, "reason": "ok"}
        )
    with pytest.raises(ValidationError):
        RankedMember.model_validate({"member_id": 1, "confidence": 0.5, "reason": ""})
