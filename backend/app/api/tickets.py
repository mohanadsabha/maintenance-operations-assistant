from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app import crud
from app.api.deps import Classifier, get_classifier
from app.db import get_db
from app.schemas import TicketCreate, TicketPage, TicketRead

router = APIRouter(prefix="/api/tickets", tags=["tickets"])

DB = Annotated[Session, Depends(get_db)]


@router.post("", response_model=TicketRead, status_code=status.HTTP_201_CREATED)
def create_ticket(
    payload: TicketCreate,
    db: DB,
    classify: Annotated[Classifier, Depends(get_classifier)],
) -> TicketRead:
    categories = crud.list_categories(db)
    result = classify(payload.description, [c.name for c in categories])
    return crud.create_ticket(db, payload, result, categories)


@router.get("", response_model=TicketPage)
def list_tickets(
    db: DB,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
) -> TicketPage:
    return crud.list_tickets(db, skip=skip, limit=limit)


@router.get("/{ticket_id}", response_model=TicketRead)
def get_ticket(ticket_id: int, db: DB) -> TicketRead:
    ticket = crud.get_ticket(db, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    return ticket
