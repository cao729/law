"""Consultation booking model."""
from datetime import datetime
from enum import Enum

from sqlalchemy import (
    Boolean, DateTime, Enum as SAEnum, ForeignKey, Integer, String, Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, IntPKMixin


class ConsultationType(str, Enum):
    TEXT = "TEXT"    # 图文咨询
    PHONE = "PHONE"  # 电话咨询


class ConsultationStatus(str, Enum):
    PENDING_CONFIRM = "PENDING_CONFIRM"  # 待确认
    ONGOING = "ONGOING"                  # 进行中
    COMPLETED = "COMPLETED"              # 已完成
    CANCELED = "CANCELED"                # 已取消


class ConsultationBooking(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "consultation_bookings"

    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False, index=True, comment="用户ID"
    )
    lawyer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("lawyer_profiles.id"), nullable=False, index=True, comment="律师ID"
    )
    type: Mapped[ConsultationType] = mapped_column(
        SAEnum(ConsultationType), nullable=False, comment="咨询类型"
    )
    desired_time: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="期望咨询时间"
    )
    status: Mapped[ConsultationStatus] = mapped_column(
        SAEnum(ConsultationStatus), default=ConsultationStatus.PENDING_CONFIRM,
        comment="订单状态"
    )
    description: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="咨询问题描述"
    )
    privacy_number: Mapped[str | None] = mapped_column(
        String(20), nullable=True, comment="隐私号"
    )
    recording_url: Mapped[str | None] = mapped_column(
        String(512), nullable=True, comment="通话录音URL"
    )
    recording_consent: Mapped[bool] = mapped_column(
        Boolean, default=False, comment="是否同意录音"
    )
    is_pro_bono: Mapped[bool] = mapped_column(
        Boolean, default=False, comment="是否公益咨询"
    )
