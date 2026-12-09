import math
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.classify import ClassifyResult
from app.models import Category, Priority, Ticket
from app.schemas import TicketCreate


def list_categories(db: Session) -> Sequence[Category]:
    return db.scalars(select(Category).order_by(Category.id)).all()


def create_ticket(
    db: Session, payload: TicketCreate, ai: ClassifyResult, categories: Sequence[Category]
) -> Ticket:
    category_ids = {c.name: c.id for c in categories}
    ticket = Ticket(
        title=payload.title,
        description=payload.description,
        priority=payload.priority,
        category_id=category_ids.get(ai.category) if ai.category else None,
        ai_summary=ai.summary,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


def list_tickets(db: Session, *, skip: int, limit: int) -> dict:
    total = db.scalar(select(func.count(Ticket.id))) or 0
    items = db.scalars(
        select(Ticket).order_by(Ticket.created_at.desc(), Ticket.id.desc()).offset(skip).limit(limit)
    ).all()
    return {
        "items": list(items),
        "total": total,
        "page": skip // limit + 1,
        "pages": max(1, math.ceil(total / limit)),
    }


def get_ticket(db: Session, ticket_id: int) -> Ticket | None:
    return db.get(Ticket, ticket_id)


def get_stats(db: Session) -> dict:
    total = db.scalar(select(func.count(Ticket.id))) or 0
    high = db.scalar(select(func.count(Ticket.id)).where(Ticket.priority == Priority.HIGH)) or 0
    most_common = db.scalar(
        select(Category.name)
        .join(Ticket, Ticket.category_id == Category.id)
        .group_by(Category.id, Category.name)
        .order_by(func.count(Ticket.id).desc(), Category.name)
        .limit(1)
    )
    return {
        "total_tickets": total,
        "most_common_category": most_common,
        "high_priority_count": high,
    }
