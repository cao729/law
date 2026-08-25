"""Notification schemas."""
from __future__ import annotations
from typing import Optional
from pydantic import BaseModel


class NotificationFilter(BaseModel):
    is_read: Optional[bool] = None
    type: Optional[str] = None
    page: int = 1
    page_size: int = 20
