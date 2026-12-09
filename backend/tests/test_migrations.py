"""Migrations against a real Postgres: `uv run pytest -m integration`.

Uses a separate `<db>_test` database on the Docker Postgres, created on demand,
so the development data is never touched.
"""

from collections.abc import Iterator

import pytest
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url

from alembic import command
from app import models  # noqa: F401
from app.core.config import BACKEND_DIR, get_settings
from app.db import Base
from app.models import DEFAULT_CATEGORIES, Priority, Status

ENUM_TYPES = {"ticket_priority": Priority, "ticket_status": Status}

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def test_db_url() -> Iterator[str]:
    dev_url = make_url(get_settings().database_url)
    test_url = dev_url.set(database=f"{dev_url.database}_test")
    admin = create_engine(dev_url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": test_url.database}
        )
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{test_url.database}"'))
    admin.dispose()
    yield test_url.render_as_string(hide_password=False)


@pytest.fixture
def alembic_config(test_db_url: str) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", test_db_url)
    return config


def test_upgrade_matches_models_then_downgrades(alembic_config, test_db_url):
    engine = create_engine(test_db_url)
    try:
        command.downgrade(alembic_config, "base")
        command.upgrade(alembic_config, "head")
        with engine.connect() as conn:
            diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
        assert diff == [], f"Models and migrations differ: {diff}"
        # Alembic does not compare ENUM values, so check them directly.
        assert enum_labels(engine) == {
            name: [member.value for member in enum_cls] for name, enum_cls in ENUM_TYPES.items()
        }

        with engine.connect() as conn:
            seeded = conn.scalars(text("SELECT name FROM categories ORDER BY id")).all()
        assert seeded == DEFAULT_CATEGORIES

        command.downgrade(alembic_config, "base")
        assert {"tickets", "categories"}.isdisjoint(inspect(engine).get_table_names())
        assert enum_labels(engine) == {}
    finally:
        engine.dispose()


def enum_labels(engine) -> dict[str, list[str]]:
    """Postgres ENUM types of this app and their labels, in declared order."""
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT t.typname, e.enumlabel FROM pg_type t JOIN pg_enum e ON e.enumtypid = t.oid "
                "WHERE t.typname = ANY(:names) ORDER BY t.typname, e.enumsortorder"
            ),
            {"names": list(ENUM_TYPES)},
        ).all()
    labels: dict[str, list[str]] = {}
    for name, label in rows:
        labels.setdefault(name, []).append(label)
    return labels
