"""Task API request and response models."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
)

Priority = Literal["Low", "Medium", "High"]
Status = Literal["Pending", "Completed"]


class TaskResponse(BaseModel):
    """Task representation returned to the authenticated owner."""

    id: str
    title: str
    description: str | None
    due_date: date | None
    priority: Priority
    status: Status

    @field_serializer("due_date")
    def serialize_due_date(self, value: date | None) -> str | None:
        """Serialize SQL DATE values as stable calendar strings."""
        return value.isoformat() if value is not None else None


class TaskCreateRequest(BaseModel):
    """Fields accepted when creating a task."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1)
    description: str | None = None
    due_date: date | None = None
    priority: Priority = "Medium"

    @field_validator("title")
    @classmethod
    def trim_title(cls, value: str) -> str:
        """Normalize user-entered titles before persistence."""
        title = value.strip()
        if not title:
            raise ValueError("title must not be blank")
        return title

    @field_serializer("due_date")
    def serialize_due_date(self, value: date | None) -> str | None:
        """Serialize SQL DATE values as stable calendar strings."""
        return value.isoformat() if value is not None else None


class TaskPatchRequest(BaseModel):
    """Fields accepted when updating a task."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = None
    description: str | None = None
    due_date: date | None = None
    priority: Priority | None = None
    status: Status | None = None

    @field_validator("title")
    @classmethod
    def trim_title(cls, value: str | None) -> str | None:
        """Normalize user-entered titles before persistence."""
        if value is None:
            raise ValueError("title must not be null")
        title = value.strip()
        if not title:
            raise ValueError("title must not be blank")
        return title

    @field_serializer("due_date")
    def serialize_due_date(self, value: date | None) -> str | None:
        """Serialize SQL DATE values as stable calendar strings."""
        return value.isoformat() if value is not None else None


__all__ = [
    "Priority",
    "Status",
    "TaskCreateRequest",
    "TaskPatchRequest",
    "TaskResponse",
]
