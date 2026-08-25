"""Order schemas."""
from __future__ import annotations
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field


class SubscribeRequest(BaseModel):
    plan_id: int
    payment_method: str = "WECHAT"


class RechargeRequest(BaseModel):
    amount: Decimal = Field(..., gt=0)
    payment_method: str = "WECHAT"


class PlanCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    tier: str = "BASIC"
    price: Decimal = Field(..., gt=0)
    original_price: Optional[Decimal] = None
    doc_gen_limit: int = 20
    case_limit: int = 50
    member_limit: int = 3
    duration_days: int = 365
    description: str = ""
