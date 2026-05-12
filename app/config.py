from __future__ import annotations

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized configuration pulled from environment variables."""

    groq_api_key: str | None = Field(default=None, env="GROQ_API_KEY")
    groq_model: str = Field(default="llama-3.3-70b-versatile")
    # Fallback models in priority order (tried if primary model fails)
    groq_fallback_models: list[str] = Field(
        default=[
            "llama-3.1-70b-versatile",
            "mixtral-8x7b-32768",
            "llama3-70b-8192",
            "gemma2-9b-it"
        ]
    )
    database_url: str = Field(
        default="postgresql://postgres:postgres@localhost:5432/factory_analytics",
        env="DATABASE_URL",
    )
    session_secret: str = Field(
        default="change-me-in-production-use-long-random-string",
        env="SESSION_SECRET",
    )
    session_cookie_name: str = Field(default="factory_session", env="SESSION_COOKIE_NAME")
    session_max_age_seconds: int = Field(default=604800, env="SESSION_MAX_AGE_SECONDS")  # 7 days
    # Self-service registration only (public /api/auth/register). Use admin UI to assign other roles.
    default_registration_role: Literal["analyst", "manager"] = Field(
        default="analyst",
        env="DEFAULT_REGISTRATION_ROLE",
    )
    request_timeout: float = Field(default=30.0)

    # Ignore keys only used by scripts (e.g. SEED_*) so .env can hold everything in one place.
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
