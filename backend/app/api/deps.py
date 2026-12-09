from collections.abc import Callable, Sequence

from app.ai.classify import ClassifyResult, classify_ticket

# (description, allowed category names) -> result
Classifier = Callable[[str, Sequence[str]], ClassifyResult]


def get_classifier() -> Classifier:
    """Tests override this dependency with a fixed classifier (no network)."""
    return classify_ticket
