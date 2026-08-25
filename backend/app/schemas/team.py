"""Team schemas."""
from __future__ import annotations
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class TaskCreate(BaseModel):
    case_id: int
    assignee_id: int
    title: str = Field(..., min_length=1, max_length=256)
    description: Optional[str] = None
    task_type: str = "OTHER"
    deadline: Optional[datetime] = None


class TaskStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(TODO|IN_PROGRESS|DONE)$")


class DiscussionCreate(BaseModel):
    case_id: int
    content: str = Field(..., min_length=1)
    mentioned_user_ids: Optional[str] = None
