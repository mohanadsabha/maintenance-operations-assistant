"""Chat model factory.

Every model is reached through OpenRouter with one key (SPEC §3). Nothing is
created at import time, so the app and the tests start without network access.
"""

from functools import lru_cache
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_openrouter import ChatOpenRouter

from app.core.config import get_settings


# Attempts per model call, applied with Runnable.with_retry by the chains.
# The SDK's own retries are off: in langchain-openrouter each `max_retries` unit
# is a ~150 s backoff window, not one attempt, which no request can wait for.
LLM_ATTEMPTS = 2


class MissingAPIKeyError(RuntimeError):
    """Raised when an AI call is attempted without OPENROUTER_API_KEY."""


@lru_cache
def get_chat_model(model: str | None = None) -> BaseChatModel:
    """Return a cached chat model. ``model`` overrides LLM_MODEL (used by evals)."""
    settings = get_settings()
    if settings.openrouter_api_key is None:
        raise MissingAPIKeyError("OPENROUTER_API_KEY is not set")

    kwargs: dict[str, Any] = {
        "model": model or settings.llm_model,
        "api_key": settings.openrouter_api_key,
        "max_tokens": settings.llm_max_tokens,
        # ChatOpenRouter's timeout is in milliseconds.
        "timeout": int(settings.llm_timeout_s * 1000),
        "max_retries": 0,
    }
    # Only sent when configured (SPEC §3.1).
    if settings.llm_temperature is not None:
        kwargs["temperature"] = settings.llm_temperature
    if settings.llm_reasoning_effort is not None:
        kwargs["reasoning"] = {"effort": settings.llm_reasoning_effort}
    return ChatOpenRouter(**kwargs)
