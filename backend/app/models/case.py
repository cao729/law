"""Case management, timeline nodes, and file storage models."""
from datetime import date as date_type, datetime as dt
from enum import Enum

from sqlalchemy import (
    Date, DateTime, Enum as SAEnum, ForeignKey, Integer,
    String, Text, BigInteger, Boolean,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, IntPKMixin


class CaseStatus(str, Enum):
    ACTIVE = "ACTIVE"      # 在办
    CLOSED = "CLOSED"      # 已结
    ARCHIVED = "ARCHIVED"  # 归档


class FilePermission(str, Enum):
    OWNER = "OWNER"    # 主办（可读写删）
    EDIT = "EDIT"      # 可编辑
    READ = "READ"      # 只读
    NONE = "NONE"      # 不可见


class Case(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "cases"

    lawyer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("lawyer_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_name: Mapped[str] = mapped_column(
        String(256), nullable=False, comment="案件名称"
    )
    cause_of_action: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="案由"
    )
    client_name: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="当事人姓名"
    )
    client_phone: Mapped[str | None] = mapped_column(
        String(20), nullable=True, comment="当事人电话"
    )
    opponent_name: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="对方当事人"
    )
    opponent_lawyer: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="对方律师"
    )
    opponent_firm: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="对方律所"
    )
    court: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="受理法院"
    )
    case_number: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="案号"
    )
    status: Mapped[CaseStatus] = mapped_column(
        SAEnum(CaseStatus), default=CaseStatus.ACTIVE, comment="案件状态"
    )
    judgment_date: Mapped[dt | None] = mapped_column(
        DateTime, nullable=True, comment="判决书签收日期"
    )
    notes: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="备注"
    )
    is_archived: Mapped[bool] = mapped_column(
        Boolean, default=False, comment="是否归档"
    )

    # Relationships
    timeline_nodes: Mapped[list["CaseTimelineNode"]] = relationship(
        "CaseTimelineNode", back_populates="case", lazy="selectin", cascade="all, delete-orphan"
    )
    files: Mapped[list["CaseFile"]] = relationship(
        "CaseFile", back_populates="case", lazy="selectin", cascade="all, delete-orphan"
    )


class CaseTimelineNode(Base, IntPKMixin):
    __tablename__ = "case_timeline_nodes"

    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cases.id", ondelete="CASCADE"), nullable=False
    )
    node_type: Mapped[str] = mapped_column(
        String(64), nullable=False, comment="节点类型: FILING/HEARING/JUDGMENT/APPEAL_DEADLINE/..."
    )
    node_name: Mapped[str] = mapped_column(
        String(128), nullable=False, comment="节点名称"
    )
    scheduled_date: Mapped[date_type] = mapped_column(
        Date, nullable=False, comment="计划日期"
    )
    actual_date: Mapped[date_type | None] = mapped_column(
        Date, nullable=True, comment="实际日期"
    )
    is_auto_generated: Mapped[bool] = mapped_column(
        Boolean, default=True, comment="是否系统自动生成"
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, default=0, comment="排序"
    )

    case: Mapped["Case"] = relationship("Case", back_populates="timeline_nodes")


class CaseFile(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "case_files"

    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cases.id", ondelete="CASCADE"), nullable=False
    )
    file_name: Mapped[str] = mapped_column(
        String(256), nullable=False, comment="文件名"
    )
    oss_key: Mapped[str] = mapped_column(
        String(512), nullable=False, comment="OSS存储Key"
    )
    file_size: Mapped[int] = mapped_column(
        BigInteger, default=0, comment="文件大小(字节)"
    )
    mime_type: Mapped[str] = mapped_column(
        String(64), default="application/octet-stream", comment="文件MIME类型"
    )
    permission: Mapped[FilePermission] = mapped_column(
        SAEnum(FilePermission), default=FilePermission.OWNER, comment="文件权限"
    )
    uploaded_by: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False, comment="上传者"
    )

    case: Mapped["Case"] = relationship("Case", back_populates="files")
