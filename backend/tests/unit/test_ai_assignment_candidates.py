"""Unit tests for AI assignment candidate profile skill formatting (feature 007 — US4)."""

from app.services.ai_assignment_service import _format_candidate_skills


def test_format_candidate_skills_with_proficiency() -> None:
    raw_skills = [
        {"name": "Python", "proficiency": "Expert"},
        {"name": "Docker", "proficiency": "Intermediate"},
        {"name": "SQL", "proficiency": None},
    ]
    formatted = _format_candidate_skills(raw_skills)
    assert formatted == ["Python (Expert)", "Docker (Intermediate)", "SQL"]


def test_format_candidate_skills_legacy_plain_strings() -> None:
    raw_skills = ["PHP", "QA", "Linux"]
    formatted = _format_candidate_skills(raw_skills)
    assert formatted == ["PHP", "QA", "Linux"]


def test_format_candidate_skills_empty() -> None:
    assert _format_candidate_skills([]) == []
