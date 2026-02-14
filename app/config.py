from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings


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
        default="postgresql://postgres:postgres@localhost:5432/factory_ai", env="DATABASE_URL"
    )
    request_timeout: float = Field(default=30.0)

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
    }
