from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import crud
from app.db import get_db
from app.schemas import CategoryRead, Health, Stats

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/stats", response_model=Stats)
def get_stats(db: Annotated[Session, Depends(get_db)]) -> Stats:
    return crud.get_stats(db)


@router.get("/categories", response_model=list[CategoryRead])
def list_categories(db: Annotated[Session, Depends(get_db)]) -> list[CategoryRead]:
    return crud.list_categories(db)


@router.get("/health", response_model=Health)
def health() -> Health:
    """Liveness only: touches neither the database nor the model."""
    return Health(status="ok")
