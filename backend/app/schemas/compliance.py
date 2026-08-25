"""Compliance schemas."""
from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, Field


class ConflictCheckRequest(BaseModel):
    party_name: str = Field(..., min_length=1)
    opponent_name: Optional[str] = None
    case_type: Optional[str] = None


class AuditLogFilter(BaseModel):
    operator_id: Optional[int] = None
    action: Optional[str] = None
    target_type: Optional[str] = None
    page: int = 1
    page_size: int = 20
