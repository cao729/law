"""Lawyer profile and law firm schemas."""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class OCRUploadRequest(BaseModel):
    """Upload ID card / license image for OCR processing."""
    image_url: str = Field(..., description="图片临时URL")


class OCRResultResponse(BaseModel):
    """OCR extraction result."""
    real_name: Optional[str] = None
    cert_number: Optional[str] = None
    firm_name: Optional[str] = None
    credit_code: Optional[str] = None


class LawyerAuthSubmitRequest(BaseModel):
    """Submit lawyer real-name verification."""
    real_name: str = Field(..., min_length=2, max_length=64)
    cert_number: str = Field(..., min_length=1, max_length=32)
    id_card_front: str = ""
    id_card_back: str = ""
    license_photo: str = ""
    practice_years: int = 0
    specialties: list[str] = Field(default_factory=list)


class LawyerProfileUpdateRequest(BaseModel):
    """Update lawyer public profile."""
    real_name: Optional[str] = None
    practice_years: Optional[int] = None
    specialties: Optional[list[str]] = None
    lawyer_type: Optional[str] = None
    homepage_phone_public: Optional[bool] = None
    bio: Optional[str] = None
    representative_cases: Optional[list[dict]] = None
    avatar_url: Optional[str] = None


class ThirdPartyLinkRequest(BaseModel):
    platform_type: str = Field(..., pattern="^(WUSONG|AOF|JUDGMENT)$")
    url: str = Field(..., min_length=1, max_length=512)


class LawFirmRegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=128)
    license_photo: str = Field(...)
    credit_code: str = Field(..., min_length=18, max_length=18)
    address: Optional[str] = None
    contact_phone: Optional[str] = None


class JoinFirmRequest(BaseModel):
    firm_id: int = Field(...)


class ApproveMemberRequest(BaseModel):
    member_id: int = Field(...)
    approve: bool = Field(...)


class LawyerHomepageResponse(BaseModel):
    id: int
    real_name: Optional[str] = None
    avatar_url: Optional[str] = None
    practice_years: int = 0
    specialties: Optional[list[str]] = None
    lawyer_type: Optional[str] = None
    verify_status: str
    homepage_phone_public: bool = False
    bio: Optional[str] = None
    representative_cases: Optional[list[dict]] = None
    firm_name: Optional[str] = None
    third_party_data: Optional[list[dict]] = None
    avg_rating: Optional[float] = None
    review_count: int = 0
    tags: Optional[list[dict]] = None

    model_config = {"from_attributes": True}
