"""Lawyer profile, law firm, and third-party link models."""
from enum import Enum

from sqlalchemy import Enum as SAEnum, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, IntPKMixin


class VerifyStatus(str, Enum):
    PENDING = "PENDING"        # 未提交/待审核
    REVIEWING = "REVIEWING"    # 审核中
    APPROVED = "APPROVED"      # 已认证
    REJECTED = "REJECTED"      # 已驳回


class LawyerType(str, Enum):
    INDIVIDUAL = "INDIVIDUAL"  # 个体律师
    FIRM_TEAM = "FIRM_TEAM"    # 律所团队


class LawFirm(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "law_firms"

    name: Mapped[str] = mapped_column(String(128), nullable=False, comment="律所名称")
    license_photo: Mapped[str | None] = mapped_column(
        String(512), nullable=True, comment="律所执业许可证照片URL"
    )
    credit_code: Mapped[str | None] = mapped_column(
        String(18), unique=True, nullable=True, comment="统一社会信用代码"
    )
    verify_status: Mapped[VerifyStatus] = mapped_column(
        SAEnum(VerifyStatus), default=VerifyStatus.PENDING, comment="认证状态"
    )
    reject_reason: Mapped[str | None] = mapped_column(
        String(512), nullable=True, comment="驳回原因"
    )
    address: Mapped[str | None] = mapped_column(
        String(256), nullable=True, comment="律所地址"
    )
    contact_phone: Mapped[str | None] = mapped_column(
        String(20), nullable=True, comment="联系电话"
    )

    # Relationships
    members: Mapped[list["LawyerProfile"]] = relationship(
        "LawyerProfile", back_populates="firm", lazy="selectin"
    )


class LawyerProfile(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "lawyer_profiles"

    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    real_name: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="真实姓名"
    )
    id_card_front: Mapped[str | None] = mapped_column(
        String(512), nullable=True, comment="身份证正面照片URL"
    )
    id_card_back: Mapped[str | None] = mapped_column(
        String(512), nullable=True, comment="身份证背面照片URL"
    )
    license_photo: Mapped[str | None] = mapped_column(
        String(512), nullable=True, comment="律师执业证照片URL"
    )
    cert_number: Mapped[str | None] = mapped_column(
        String(32), unique=True, nullable=True, comment="执业证号"
    )
    firm_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("law_firms.id", ondelete="SET NULL"), nullable=True
    )
    verify_status: Mapped[VerifyStatus] = mapped_column(
        SAEnum(VerifyStatus), default=VerifyStatus.PENDING, comment="认证状态"
    )
    reject_reason: Mapped[str | None] = mapped_column(
        String(512), nullable=True, comment="驳回原因"
    )
    practice_years: Mapped[int] = mapped_column(
        Integer, default=0, comment="执业年限"
    )
    specialties: Mapped[dict | None] = mapped_column(
        JSON, nullable=True, comment="擅长领域(JSON数组)"
    )
    lawyer_type: Mapped[LawyerType] = mapped_column(
        SAEnum(LawyerType), default=LawyerType.INDIVIDUAL, comment="执业类型"
    )
    homepage_phone_public: Mapped[bool] = mapped_column(
        default=False, comment="电话是否公开"
    )
    bio: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="个人简介"
    )
    representative_cases: Mapped[dict | None] = mapped_column(
        JSON, nullable=True, comment="代表性项目/案例"
    )
    avatar_url: Mapped[str | None] = mapped_column(
        String(512), nullable=True, comment="头像URL"
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="lawyer_profile")
    firm: Mapped["LawFirm | None"] = relationship("LawFirm", back_populates="members")
    third_party_links: Mapped[list["ThirdPartyLink"]] = relationship(
        "ThirdPartyLink", back_populates="lawyer", lazy="selectin"
    )


class ThirdPartyLink(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "third_party_links"

    lawyer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("lawyer_profiles.id", ondelete="CASCADE"), nullable=False
    )
    platform_type: Mapped[str] = mapped_column(
        SAEnum("WUSONG", "AOF", "JUDGMENT", name="platform_type_enum"),
        nullable=False,
        comment="平台类型: WUSONG(无讼), AOF(北大法宝), JUDGMENT(裁判文书网)",
    )
    url: Mapped[str] = mapped_column(String(512), nullable=False, comment="个人主页URL")
    scraped_cases_count: Mapped[int] = mapped_column(
        Integer, default=0, comment="抓取的案例数"
    )
    scraped_years: Mapped[int] = mapped_column(
        Integer, default=0, comment="推算的从业年限"
    )

    lawyer: Mapped["LawyerProfile"] = relationship(
        "LawyerProfile", back_populates="third_party_links"
    )
