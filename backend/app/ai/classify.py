"""Phase 0 AI: category + summary, run in parallel. Replaced by ai/intake.py in Phase 1.

The allowed categories are passed in (they come from the `categories` table),
so adding a category needs no code change.
"""

import logging
import re
from collections.abc import Sequence
from dataclasses import dataclass

from langchain_core.language_models import BaseChatModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import Runnable, RunnableParallel

from app.ai.llm import LLM_ATTEMPTS, get_chat_model
from app.ai.prompts import CATEGORY_PROMPT, SUMMARY_PROMPT

logger = logging.getLogger(__name__)

FALLBACK_CATEGORY = "General"
DEFAULT_SUMMARY = "Maintenance issue reported"
SUMMARY_MAX_LENGTH = 255
# The prompt asks for at most 10 words; anything far longer is the model
# explaining itself (e.g. after a prompt-injection attempt), not a summary.
SUMMARY_MAX_WORDS = 20


@dataclass(frozen=True)
class ClassifyResult:
    category: str | None  # a name from the allowed list, or None if no fallback exists
    summary: str


def fallback_result(categories: Sequence[str]) -> ClassifyResult:
    category = FALLBACK_CATEGORY if FALLBACK_CATEGORY in categories else None
    return ClassifyResult(category=category, summary=DEFAULT_SUMMARY)


def build_classify_chain(model: BaseChatModel) -> Runnable:
    """Both chains run concurrently in one ``invoke`` (RunnableParallel).

    Each model call is tried at most LLM_ATTEMPTS times (worst case about
    LLM_ATTEMPTS x LLM_TIMEOUT_S), then classify_ticket falls back.
    """
    parser = StrOutputParser()
    retrying_model = model.with_retry(stop_after_attempt=LLM_ATTEMPTS)
    return RunnableParallel(
        category=CATEGORY_PROMPT | retrying_model | parser,
        summary=SUMMARY_PROMPT | retrying_model | parser,
    )


def normalize_category(raw: str, categories: Sequence[str]) -> str | None:
    """Map the model's reply to one of ``categories``; anything unclear becomes the fallback."""
    text = raw.strip().strip("\"'`*.").strip()
    for name in categories:
        if text.lower() == name.lower():
            return name
    # Tolerate wrappers like "Category: HVAC", but only if exactly one name appears.
    found = [n for n in categories if re.search(rf"\b{re.escape(n)}\b", raw, re.IGNORECASE)]
    if len(found) == 1:
        return found[0]
    fallback = fallback_result(categories).category
    logger.warning("Unexpected category reply %r; using %s", raw, fallback)
    return fallback


def clean_summary(raw: str) -> str:
    """First line, first sentence, no quotes; too long or empty -> the default."""
    lines = [line.strip() for line in raw.strip().splitlines() if line.strip()]
    if not lines:
        return DEFAULT_SUMMARY
    first_sentence = re.split(r"(?<=[.!?])\s+", lines[0], maxsplit=1)[0]
    summary = first_sentence.strip("\"'`*").rstrip(".").strip()
    if not summary or len(summary.split()) > SUMMARY_MAX_WORDS:
        return DEFAULT_SUMMARY
    return summary[:SUMMARY_MAX_LENGTH]


def classify_ticket(description: str, categories: Sequence[str]) -> ClassifyResult:
    """Never raises: any failure returns the fallback, so ticket creation never fails."""
    if not categories:
        logger.error("No categories configured; skipping classification")
        return fallback_result(categories)
    try:
        raw = build_classify_chain(get_chat_model()).invoke(
            {
                "description": description,
                "categories": ", ".join(categories),
                "fallback": FALLBACK_CATEGORY,
            }
        )
    except Exception:
        logger.exception("Classification failed; using fallback values")
        return fallback_result(categories)
    return ClassifyResult(
        category=normalize_category(raw["category"], categories),
        summary=clean_summary(raw["summary"]),
    )
