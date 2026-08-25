"""Knowledge schemas."""
from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, Field


class RegulationSearch(BaseModel):
    keyword: Optional[str] = None
    category: Optional[str] = None
    status: Optional[str] = None
    page: int = 1
    page_size: int = 20


class CaseLawSearch(BaseModel):
    keyword: Optional[str] = None
    cause_of_action: Optional[str] = None
    court_level: Optional[str] = None
    province: Optional[str] = None
    year: Optional[int] = None
    page: int = 1
    page_size: int = 20


class SemanticSearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    top_k: int = Field(default=5, ge=1, le=20)
