from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Priority(StrEnum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


class Status(StrEnum):
    PENDING = "Pending"
    IN_PROGRESS = "In Progress"
    COMPLETED = "Completed"


# Seeded by migration 0001. "General" must exist: it is the AI fallback.
DEFAULT_CATEGORIES = ["Plumbing", "Electrical", "HVAC", "Furniture", "General"]


def _pg_enum(enum_cls: type[StrEnum], name: str) -> Enum:
    """A native Postgres ENUM type holding the readable values ("In Progress", not "IN_PROGRESS").

    The types are created by migrations (SPEC §6.3); adding a value needs a new
    migration with ``ALTER TYPE ... ADD VALUE``.
    """
    return Enum(
        enum_cls,
        name=name,
        values_callable=lambda e: [member.value for member in e],
        validate_strings=True,
    )


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Category(Base):
    """Lookup table: a category can be added without a migration or code change.

    The AI classifier reads the current names from here (SPEC §6.3).
    """

    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)


class Ticket(Base):
    __tablename__ = "tickets"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text)
    priority: Mapped[Priority] = mapped_column(
        _pg_enum(Priority, "ticket_priority"), default=Priority.LOW
    )
    status: Mapped[Status] = mapped_column(
        _pg_enum(Status, "ticket_status"), default=Status.PENDING
    )
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"), index=True
    )
    ai_summary: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), onupdate=_utcnow
    )

    category: Mapped[Category | None] = relationship(lazy="joined")

    @property
    def category_name(self) -> str | None:
        return self.category.name if self.category else None
