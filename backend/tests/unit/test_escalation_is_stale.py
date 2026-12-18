"""Unit lock on `escalation_service.is_stale` (feature 017, T018).

The team_workload tool composes this public helper — never restates the
rule (FR-010). Thresholds quoted verbatim: critical 2 / high 5 / medium 10
/ low 14 days; exactly at the threshold IS stale (see the helper's own
docstring).
"""

from datetime import datetime, timedelta

from app.services.escalation_service import STALENESS_THRESHOLD_DAYS, is_stale

NOW = datetime(2026, 12, 18, 12, 0, 0)


def test_threshold_constants_are_2_5_10_14() -> None:
    assert STALENESS_THRESHOLD_DAYS == {
        "critical": 2,
        "high": 5,
        "medium": 10,
        "low": 14,
    }


def test_at_threshold_is_stale() -> None:
    assert is_stale("critical", NOW - timedelta(days=2), NOW) is True
    assert is_stale("high", NOW - timedelta(days=5), NOW) is True
    assert is_stale("medium", NOW - timedelta(days=10), NOW) is True
    assert is_stale("low", NOW - timedelta(days=14), NOW) is True


def test_one_day_before_threshold_is_not_stale() -> None:
    assert is_stale("critical", NOW - timedelta(days=1), NOW) is False
    assert is_stale("high", NOW - timedelta(days=4), NOW) is False
    assert is_stale("medium", NOW - timedelta(days=9), NOW) is False
    assert is_stale("low", NOW - timedelta(days=13), NOW) is False


def test_recent_activity_is_not_stale() -> None:
    assert is_stale("critical", NOW - timedelta(hours=1), NOW) is False
    assert is_stale("low", NOW, NOW) is False
