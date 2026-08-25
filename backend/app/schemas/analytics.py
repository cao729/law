"""Analytics schemas."""
from __future__ import annotations
from typing import Optional
from pydantic import BaseModel


class AnalyticsFilter(BaseModel):
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    case_type: Optional[str] = None
