"""Review and lawyer tag models for the reputation system."""
from sqlalchemy import (
    Boolean, CheckConstraint, Float, ForeignKey, Integer, String, Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, IntPKMixin


class Review(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "reviews"

    booking_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("consultation_bookings.id"), nullable=False, unique=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False
    )
    lawyer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("lawyer_profiles.id"), nullable=False, index=True
    )
    rating_professional: Mapped[int] = mapped_column(
        Integer, nullable=False, comment="专业能力评分 1-5"
    )
    rating_speed: Mapped[int] = mapped_column(
        Integer, nullable=False, comment="响应速度评分 1-5"
    )
    rating_attitude: Mapped[int] = mapped_column(
        Integer, nullable=False, comment="服务态度评分 1-5"
    )
    comment: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="评价内容"
    )
    is_anonymous: Mapped[bool] = mapped_column(
        Boolean, default=False, comment="是否匿名"
    )

    __table_args__ = (
        CheckConstraint("rating_professional BETWEEN 1 AND 5", name="chk_rating_professional"),
        CheckConstraint("rating_speed BETWEEN 1 AND 5", name="chk_rating_speed"),
        CheckConstraint("rating_attitude BETWEEN 1 AND 5", name="chk_rating_attitude"),
    )


class LawyerTag(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "lawyer_tags"

    lawyer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("lawyer_profiles.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    tag_name: Mapped[str] = mapped_column(
        String(64), nullable=False, comment="标签名称"
    )
    tag_category: Mapped[str] = mapped_column(
        String(32), nullable=False, comment="标签分类: expertise/rating/efficiency"
    )
    score: Mapped[float] = mapped_column(
        Float, default=0.0, comment="标签评分"
    )
    source: Mapped[str] = mapped_column(
        String(32), default="AUTO", comment="来源: AUTO/MANUAL"
    )
