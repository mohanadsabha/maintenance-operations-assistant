"""Shared fixtures: in-memory SQLite and a fixed classifier, so no test touches
Postgres or makes a network call."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import StaticPool, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.ai.classify import ClassifyResult
from app.api.deps import get_classifier
from app.db import Base, get_db
from app.main import app
from app.models import DEFAULT_CATEGORIES, Category

FIXED_RESULT = ClassifyResult(category="Plumbing", summary="Kitchen faucet is leaking")

test_engine = create_engine(
    "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
)
TestingSession = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)


def _override_get_db() -> Iterator[Session]:
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def _tables() -> Iterator[None]:
    Base.metadata.create_all(test_engine)
    with TestingSession() as db:  # same rows migration 0001 seeds
        db.add_all(Category(name=name) for name in DEFAULT_CATEGORIES)
        db.commit()
    yield
    Base.metadata.drop_all(test_engine)


@pytest.fixture
def classify_calls() -> list[tuple[str, list[str]]]:
    """(description, allowed categories) the API sent to the classifier, in order."""
    return []


@pytest.fixture
def db() -> Iterator[Session]:
    with TestingSession() as session:
        yield session


@pytest.fixture
def client(classify_calls: list[tuple[str, list[str]]]) -> Iterator[TestClient]:
    def fake_classify(description: str, categories) -> ClassifyResult:
        classify_calls.append((description, list(categories)))
        return FIXED_RESULT

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_classifier] = lambda: fake_classify
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
