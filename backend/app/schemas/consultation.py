"""Consultation schemas."""
from __future__ import annotations
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class BookingCreate(BaseModel):
    lawyer_id: int
    type: str = Field(..., pattern="^(TEXT|PHONE)$")
    desired_time: Optional[datetime] = None
    description: Optional[str] = None
    recording_consent: bool = False


class BookingStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(CONFIRMED|COMPLETED|CANCELED|ONGOING)$")
