from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models import Priority, Status

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class TicketCreate(BaseModel):
    title: Title
    description: Description
    priority: Priority = Priority.LOW


class TicketRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    priority: Priority
    status: Status
    # The category's name, read from the joined `categories` row.
    category: str | None = Field(validation_alias="category_name")
    ai_summary: str | None
    created_at: datetime
    updated_at: datetime


class CategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class TicketPage(BaseModel):
    items: list[TicketRead]
    total: int
    page: int
    pages: int


class Stats(BaseModel):
    total_tickets: int
    most_common_category: str | None
    high_priority_count: int


class Health(BaseModel):
    status: str
