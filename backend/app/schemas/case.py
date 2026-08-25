"""Case schemas."""
from __future__ import annotations
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class CaseCreate(BaseModel):
    case_name: str = Field(..., min_length=1, max_length=256)
    cause_of_action: Optional[str] = None
    client_name: Optional[str] = None
    client_phone: Optional[str] = None
    opponent_name: Optional[str] = None
    opponent_lawyer: Optional[str] = None
    opponent_firm: Optional[str] = None
    court: Optional[str] = None
    case_number: Optional[str] = None
    notes: Optional[str] = None


class CaseUpdate(BaseModel):
    case_name: Optional[str] = None
    cause_of_action: Optional[str] = None
    client_name: Optional[str] = None
    client_phone: Optional[str] = None
    opponent_name: Optional[str] = None
    opponent_lawyer: Optional[str] = None
    opponent_firm: Optional[str] = None
    court: Optional[str] = None
    case_number: Optional[str] = None
    notes: Optional[str] = None
    status: Optional[str] = None


class TimelineNodeCreate(BaseModel):
    node_name: str = Field(..., min_length=1, max_length=128)
    scheduled_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    actual_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    node_type: str = Field(
        default="CUSTOM",
        pattern=r"^(FILING|EVIDENCE_DEADLINE|EXCHANGE|HEARING|JUDGMENT|APPEAL_DEADLINE|CUSTOM)$",
    )


class TimelineNodeUpdate(BaseModel):
    node_name: Optional[str] = None
    scheduled_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    actual_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
