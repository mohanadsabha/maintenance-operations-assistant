"""Application settings, read from environment variables and ``backend/.env``."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]

ReasoningEffort = Literal["none", "minimal", "low", "medium", "high", "xhigh"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+psycopg://app:app@localhost:5432/maintenance"

    # The only model key in the project (SPEC §3). Without it the app still
    # runs, but every AI call falls back to default values.
    openrouter_api_key: SecretStr | None = None
    llm_model: str = "anthropic/claude-haiku-5.5"
    llm_max_tokens: int = 256
    llm_timeout_s: float = 20.0
    # Not sent unless set: current Claude models reject non-default sampling.
    llm_temperature: float | None = None
    # Classification needs no reasoning; reasoning tokens are billed as output.
    llm_reasoning_effort: ReasoningEffort | None = "none"

    frontend_origins: str = "http://localhost:3000"

    @field_validator("openrouter_api_key", "llm_temperature", "llm_reasoning_effort", mode="before")
    @classmethod
    def _empty_is_unset(cls, value: object) -> object:
        """`KEY=` in .env means "not set", not an empty string."""
        return None if isinstance(value, str) and not value.strip() else value

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.frontend_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
