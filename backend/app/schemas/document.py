"""Document schemas."""
from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, Field


class DocumentCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=256)
    template_id: Optional[int] = None
    case_id: Optional[int] = None


class DocumentContentUpdate(BaseModel):
    content: dict  # TipTap JSON


class DocumentGenerate(BaseModel):
    params: dict = Field(default_factory=dict)


class AnnotationCreate(BaseModel):
    content: str = Field(..., min_length=1)
    anchor_position: Optional[int] = None
    parent_id: Optional[int] = None


class AnnotationResolve(BaseModel):
    resolved: bool = True


class ComplianceCheckResult(BaseModel):
    issues: list[dict] = Field(default_factory=list)
    score: int = 0
