"""Notification model for real-time messaging via WebSocket and email."""
from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, IntPKMixin


class Notification(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "notifications"

    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    type: Mapped[str] = mapped_column(
        String(64), nullable=False,
        comment="通知类型: CONSULTATION_NEW/PAYMENT_RECEIVED/LAW_UPDATE/DEADLINE_REMINDER/..."
    )
    title: Mapped[str] = mapped_column(
        String(256), nullable=False, comment="通知标题"
    )
    content: Mapped[str] = mapped_column(
        Text, nullable=False, comment="通知内容"
    )
    is_read: Mapped[bool] = mapped_column(
        Boolean, default=False, comment="是否已读"
    )
    related_type: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="关联类型: case/document/consultation"
    )
    related_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="关联ID"
    )
    extra_data: Mapped[dict | None] = mapped_column(
        JSON, nullable=True, comment="扩展数据"
    )
