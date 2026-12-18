"""Application settings — environment-driven via Pydantic Settings.

Secrets and connection details come from the environment only and are never
committed (constitution: stack boundary rules).
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "mysql+asyncmy://root:@localhost:3306/ticket_management"
    # Test rig may point at a separate throwaway database.
    test_database_url: str = (
        "mysql+asyncmy://root:@localhost:3306/ticket_management_test"
    )

    session_ttl_days: int = 7
    lockout_threshold: int = 5
    lockout_window_minutes: int = 15

    # Set to true behind TLS in production; off by default for local http dev.
    cookie_secure: bool = False

    skill_tag_max: int = 20

    # AI assignment (feature 004, research D8). An empty key disables the
    # whole AI flow: the background task records an `ai_fallback` history
    # entry with reason "disabled" and every ticket behaves exactly as 003.
    # The key must come from the environment file only (feature 010) — it is
    # never hardcoded here or committed anywhere.
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    openai_timeout_seconds: float = 10.0

    # MCP tools server (feature 017, research D2). Binds the standalone MCP
    # server to exactly one identity by email. EMPTY disables the server:
    # it starts fail-closed and every tool answers `unavailable` without
    # touching the database — never implicit data access.
    mcp_user_email: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
