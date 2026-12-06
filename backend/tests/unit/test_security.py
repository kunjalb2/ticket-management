"""Unit tests for security primitives (T006, research D2/D1)."""

from app.core.security import (
    generate_session_token,
    hash_password,
    hash_session_token,
    verify_password,
)


def test_hash_verify_roundtrip() -> None:
    h = hash_password("s3cret-password")
    assert h != "s3cret-password"
    assert verify_password(h, "s3cret-password")


def test_wrong_password_fails() -> None:
    h = hash_password("correct-horse")
    assert not verify_password(h, "wrong-battery")


def test_hash_is_argon2id_one_way() -> None:
    assert hash_password("x").startswith("$argon2id$")


def test_session_token_random_and_hashed() -> None:
    t1, t2 = generate_session_token(), generate_session_token()
    assert t1 != t2
    digest = hash_session_token(t1)
    assert len(digest) == 64  # sha256 hex — raw token never stored
    assert t1 not in digest
