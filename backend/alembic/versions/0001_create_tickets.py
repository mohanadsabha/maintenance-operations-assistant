"""create categories and tickets

Revision ID: 0001
Revises:
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Native Postgres ENUM types (SPEC §6.3). Values must match app/models.py.
# To add a value later: a new migration with `ALTER TYPE <name> ADD VALUE '<value>'`.
ticket_priority = sa.Enum("Low", "Medium", "High", name="ticket_priority")
ticket_status = sa.Enum("Pending", "In Progress", "Completed", name="ticket_status")

# Initial rows of the categories lookup table. "General" is the AI fallback.
INITIAL_CATEGORIES = ["Plumbing", "Electrical", "HVAC", "Furniture", "General"]


def upgrade() -> None:
    categories = op.create_table(
        "categories",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(50), nullable=False, unique=True),
    )
    op.bulk_insert(categories, [{"name": name} for name in INITIAL_CATEGORIES])

    # create_table also creates the two ENUM types.
    op.create_table(
        "tickets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("priority", ticket_priority, nullable=False),
        sa.Column("status", ticket_status, nullable=False),
        sa.Column(
            "category_id",
            sa.Integer(),
            sa.ForeignKey("categories.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column("ai_summary", sa.String(255), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_tickets_created_at", "tickets", ["created_at"])
    op.create_index("ix_tickets_category_id", "tickets", ["category_id"])


def downgrade() -> None:
    op.drop_index("ix_tickets_category_id", table_name="tickets")
    op.drop_index("ix_tickets_created_at", table_name="tickets")
    op.drop_table("tickets")
    op.drop_table("categories")
    # Dropping a table does not drop its types.
    op.execute("DROP TYPE IF EXISTS ticket_status")
    op.execute("DROP TYPE IF EXISTS ticket_priority")
