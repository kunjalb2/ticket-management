"""Unit tests for category schema edge rules (T004 — FR-004/FR-005/FR-007,
research D2/D3)."""

import pytest
from pydantic import ValidationError

from app.schemas.category import CategoryCreate, CategoryUpdate


def test_name_is_trimmed_on_validation() -> None:
    assert CategoryCreate(name="  Bug  ").name == "Bug"


def test_blank_after_trim_rejected() -> None:
    with pytest.raises(ValidationError):
        CategoryCreate(name="   ")
    with pytest.raises(ValidationError):
        CategoryCreate(name="\t\n")


def test_description_over_500_rejected() -> None:
    with pytest.raises(ValidationError):
        CategoryCreate(name="Bug", description="x" * 501)


def test_create_flag_defaults_false() -> None:
    assert CategoryCreate(name="Bug").needs_approval is False
    assert CategoryCreate(name="Bug", needs_approval=True).needs_approval is True


def test_update_explicit_false_and_absent_are_distinct() -> None:
    # FR-007: explicit false must be appliable; absent (None) means unchanged.
    assert CategoryUpdate(needs_approval=False).needs_approval is False
    assert CategoryUpdate().needs_approval is None
    assert CategoryUpdate(needs_approval=True).needs_approval is True


def test_update_name_trimmed_and_blank_rejected() -> None:
    assert CategoryUpdate(name="  QA  ").name == "QA"
    with pytest.raises(ValidationError):
        CategoryUpdate(name="  ")
