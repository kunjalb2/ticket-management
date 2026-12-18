"""Unit tests for backend configuration loading (feature 010).

Covers the env-file contract: precedence (real env var > .env file >
in-code default), missing/partial files fall back to defaults (FR-009),
malformed typed values fail fast naming the setting (FR-010), and the
secret-free source rule (FR-004 — US2 tests live here too, T012).

Tests never touch the real `backend/.env`; every file-based case uses
`tmp_path`.
"""

import re
from pathlib import Path

from dotenv import dotenv_values, load_dotenv

import pytest
from pydantic import ValidationError
from pydantic_settings import BaseSettings

from app.core.config import Settings

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _settings_from(tmp_path: Path, content: str) -> Settings:
    env_file = tmp_path / ".env"
    env_file.write_text(content, encoding="utf-8")
    return Settings(_env_file=env_file, _env_file_encoding="utf-8")


class TestPrecedence:
    def test_real_env_var_wins_over_env_file(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """FR-008: a real environment variable beats the .env file value."""
        monkeypatch.setenv("SESSION_TTL_DAYS", "3")
        settings = _settings_from(tmp_path, "SESSION_TTL_DAYS=9\n")
        assert settings.session_ttl_days == 3

    def test_env_file_beats_in_code_default(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("SESSION_TTL_DAYS", raising=False)
        settings = _settings_from(tmp_path, "SESSION_TTL_DAYS=9\n")
        assert settings.session_ttl_days == 9


class TestMissingAndPartialFiles:
    def test_missing_env_file_falls_back_to_defaults(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """FR-009: a nonexistent file is not an error; defaults apply."""
        monkeypatch.delenv("SESSION_TTL_DAYS", raising=False)
        settings = Settings(
            _env_file=tmp_path / "does-not-exist.env",
            _env_file_encoding="utf-8",
        )
        assert settings.session_ttl_days == 7
        assert settings.lockout_threshold == 5

    def test_partial_file_leaves_other_fields_at_defaults(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """FR-009: omitted settings keep their in-code safe defaults."""
        monkeypatch.delenv("SESSION_TTL_DAYS", raising=False)
        settings = _settings_from(tmp_path, "SESSION_TTL_DAYS=3\n")
        assert settings.session_ttl_days == 3
        assert settings.lockout_threshold == 5
        assert settings.lockout_window_minutes == 15
        assert settings.cookie_secure is False
        assert settings.skill_tag_max == 20
        assert settings.openai_timeout_seconds == 10.0


class TestMalformedValues:
    def test_malformed_int_fails_fast_naming_the_setting(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """FR-010: a wrong-typed value aborts startup naming the field."""
        monkeypatch.delenv("SESSION_TTL_DAYS", raising=False)
        with pytest.raises(ValidationError) as excinfo:
            _settings_from(tmp_path, "SESSION_TTL_DAYS=seven\n")
        assert "session_ttl_days" in str(excinfo.value)

    def test_malformed_float_fails_fast(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("OPENAI_TIMEOUT_SECONDS", raising=False)
        with pytest.raises(ValidationError):
            _settings_from(tmp_path, "OPENAI_TIMEOUT_SECONDS=soon\n")

    def test_app_creation_fails_fast_on_malformed_env(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """FR-010 end to end: a malformed env value must abort STARTUP —
        create_app() validates settings, it must not defer to first request."""
        from app.main import create_app

        from app.core.config import get_settings

        monkeypatch.setenv("SESSION_TTL_DAYS", "seven")
        get_settings.cache_clear()
        with pytest.raises(ValidationError) as excinfo:
            create_app()
        assert "session_ttl_days" in str(excinfo.value)
        get_settings.cache_clear()


_CREDENTIAL_PATTERN = r"sk-[A-Za-z0-9_\-]{20,}"


class TestNoSecretsInSource:
    def test_config_source_has_no_credential(self) -> None:
        """FR-004 (US2): no credential-shaped string anywhere in the
        settings source. Fails while a live key is hardcoded as default."""
        source = (BACKEND_DIR / "app" / "core" / "config.py").read_text(
            encoding="utf-8"
        )
        assert re.search(_CREDENTIAL_PATTERN, source) is None

    def test_bare_settings_default_to_empty_ai_key(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """FR-011 (US2): with no env/file sources, the AI key default is the
        empty-string 'disabled' sentinel, never a credential."""
        for var in (
            "OPENAI_API_KEY",
            "DATABASE_URL",
            "TEST_DATABASE_URL",
            "SESSION_TTL_DAYS",
        ):
            monkeypatch.delenv(var, raising=False)
        settings = Settings(
            _env_file=BACKEND_DIR / "does-not-exist.env",  # type: ignore[arg-type]
        )
        assert settings.openai_api_key == ""

    @pytest.mark.parametrize(
        "template",
        ["backend/.env.example", "frontend/.env.example"],
    )
    def test_committed_templates_contain_no_credentials(
        self, template: str
    ) -> None:
        """FR-005 (US2): committed templates hold placeholders only."""
        path = BACKEND_DIR.parent / template
        if not path.exists():
            pytest.skip(f"{template} not created yet (US4 task)")
        assert re.search(_CREDENTIAL_PATTERN, path.read_text(encoding="utf-8")) is None


class TestTestEnvFile:
    """US3: the committed test environment file (contracts/test-env.md)."""

    @property
    def test_env_path(self) -> Path:
        return BACKEND_DIR / ".env.testing"

    def test_test_env_file_parses_with_expected_values(self) -> None:
        """FR-006/FR-007: .env.testing exists and pins the test rig values."""
        assert self.test_env_path.exists(), "backend/.env.testing must exist"
        values = dotenv_values(self.test_env_path)
        test_db_url = values.get("TEST_DATABASE_URL")
        assert test_db_url is not None
        assert test_db_url.endswith("ticket_management_test")
        assert values.get("OPENAI_API_KEY") == ""

    def test_test_env_file_never_targets_dev_database(self) -> None:
        """research D2: no DATABASE_URL line — the suite must never be able
        to reach the dev database via this file."""
        content = self.test_env_path.read_text(encoding="utf-8")
        for line in content.splitlines():
            stripped = line.strip()
            if stripped.startswith("DATABASE_URL"):
                pytest.fail(f".env.testing must not set DATABASE_URL: {line}")

    def test_load_dotenv_does_not_override_real_env_vars(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """FR-008 × research D1: override=False semantics — a pre-set real
        environment variable survives the .env.testing load."""
        env_file = tmp_path / ".env.testing"
        env_file.write_text("SESSION_TTL_DAYS=9\n", encoding="utf-8")
        monkeypatch.setenv("SESSION_TTL_DAYS", "3")
        load_dotenv(env_file, override=False)
        import os

        assert os.environ["SESSION_TTL_DAYS"] == "3"

    def test_test_process_settings_use_env_testing_key(self) -> None:
        """Regression (feature 015): the cached settings singleton in a test
        process must carry .env.testing's empty OPENAI_API_KEY. conftest
        loads .env.testing before any app import because importing app.main
        executes module-level create_app() whose startup get_settings() call
        caches the singleton — reordering that leaked the personal .env key
        into every test process and fired real background AI tasks."""
        from app.core.config import get_settings

        assert get_settings().openai_api_key == ""


class TestTemplateParity:
    """US4 / SC-005: committed templates document every supported setting —
    no drift in either direction."""

    def test_backend_example_lists_exactly_the_settings_fields(self) -> None:
        """Keys in backend/.env.example == Settings model fields (SC-005)."""
        path = BACKEND_DIR / ".env.example"
        content = path.read_text(encoding="utf-8")
        listed = {
            line.split("=", 1)[0].strip().upper()
            for line in content.splitlines()
            if "=" in line and not line.strip().startswith("#")
        }
        expected = {field.upper() for field in Settings.model_fields}
        assert listed == expected, (
            f"template drift — missing: {sorted(expected - listed)}, "
            f"dead: {sorted(listed - expected)}"
        )


class TestMcpUserEmail:
    """Feature 017 (research D2): the MCP server's configured identity."""

    def test_mcp_user_email_defaults_to_empty(self) -> None:
        """Empty default = fail-closed/disabled: the MCP server can never
        start with implicit data access."""
        settings = Settings(
            _env_file=BACKEND_DIR / "does-not-exist.env"  # type: ignore[arg-type]
        )
        assert settings.mcp_user_email == ""

    def test_mcp_user_email_documented_in_backend_example(self) -> None:
        """Feature-010 discipline: the setting is documented in
        backend/.env.example with a comment explaining what it binds."""
        content = (BACKEND_DIR / ".env.example").read_text(encoding="utf-8")
        assert "MCP_USER_EMAIL=" in content
        comment_lines = [
            line.lower()
            for line in content.splitlines()
            if line.strip().startswith("#") and "mcp" in line.lower()
        ]
        assert comment_lines, "MCP_USER_EMAIL needs an explanatory comment"
