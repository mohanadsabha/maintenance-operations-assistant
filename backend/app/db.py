"""Database engine, session factory and declarative base.

Creating the engine does not open a connection, so importing this module
never touches the database.
"""

from collections.abc import Iterator

from sqlalchemy import create_engine, make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

_url = make_url(get_settings().database_url)
# Fail fast (instead of hanging every request) when Postgres is down.
_connect_args = {"connect_timeout": 5} if _url.get_backend_name() == "postgresql" else {}

engine = create_engine(_url, pool_pre_ping=True, connect_args=_connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
