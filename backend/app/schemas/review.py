"""Review schemas."""
from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, Field


class ReviewCreate(BaseModel):
    booking_id: int
    rating_professional: int = Field(..., ge=1, le=5)
    rating_speed: int = Field(..., ge=1, le=5)
    rating_attitude: int = Field(..., ge=1, le=5)
    comment: Optional[str] = None
    is_anonymous: bool = False
