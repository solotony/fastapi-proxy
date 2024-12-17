"""Price list API schemas."""

import uuid
from typing import Literal

from pydantic import BaseModel, Field


class CreatePriceListRequest(BaseModel):
    """Request body for creating a generation task."""

    hotel_id: str = Field(min_length=1, max_length=64)
    program_id: str = Field(min_length=1, max_length=64)


class CreatePriceListResponse(BaseModel):
    """Response when a generation task is accepted."""

    status: Literal["accepted"] = "accepted"
    task_id: uuid.UUID


class ProcessingResponse(BaseModel):
    """Response when price list is being generated."""

    status: Literal["processing"] = "processing"
    message: str = "Price list is being generated. Please try again later."


class InvalidateRequest(BaseModel):
    """Request body for cache invalidation."""

    hotel_id: str | None = None
    program_id: str | None = None
    all: bool = False


class InvalidateResponse(BaseModel):
    """Response after cache invalidation."""

    status: Literal["ok"] = "ok"
    deleted_keys: int
