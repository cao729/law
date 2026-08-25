"""Document (AI-generated legal documents), annotations, and templates."""
from enum import Enum

from sqlalchemy import (
    Boolean, Enum as SAEnum, ForeignKey, Integer, JSON, String, Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, IntPKMixin


class DocumentStatus(str, Enum):
    DRAFT = "DRAFT"
    FINAL = "FINAL"


class Document(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "documents"

    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("cases.id", ondelete="SET NULL"), nullable=True
    )
    template_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("document_templates.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(
        String(256), nullable=False, comment="文书标题"
    )
    content: Mapped[dict | None] = mapped_column(
        JSON, nullable=True, comment="TipTap 富文本 JSON 内容"
    )
    status: Mapped[DocumentStatus] = mapped_column(
        SAEnum(DocumentStatus), default=DocumentStatus.DRAFT, comment="状态"
    )
    dify_task_id: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="Dify 工作流任务 ID"
    )
    compliance_check_result: Mapped[dict | None] = mapped_column(
        JSON, nullable=True, comment="合规检测结果 (JSON)"
    )

    annotations: Mapped[list["DocumentAnnotation"]] = relationship(
        "DocumentAnnotation", back_populates="document", lazy="selectin",
        cascade="all, delete-orphan"
    )


class DocumentAnnotation(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "document_annotations"

    document_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False
    )
    content: Mapped[str] = mapped_column(Text, nullable=False, comment="批注内容")
    resolved: Mapped[bool] = mapped_column(Boolean, default=False, comment="是否解决")
    parent_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("document_annotations.id", ondelete="CASCADE"),
        nullable=True, comment="父批注ID（用于回复嵌套）"
    )
    # Position in the document (TipTap node position reference)
    anchor_position: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="批注锚点位置"
    )

    document: Mapped["Document"] = relationship("Document", back_populates="annotations")
    replies: Mapped[list["DocumentAnnotation"]] = relationship(
        "DocumentAnnotation", lazy="selectin"
    )


class DocumentTemplate(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "document_templates"

    category: Mapped[str] = mapped_column(
        String(64), nullable=False, comment="一级分类: 民事诉讼/刑事诉讼/行政/非诉"
    )
    sub_category: Mapped[str] = mapped_column(
        String(128), nullable=False, comment="二级分类: 起诉状→民间借贷→原告"
    )
    name: Mapped[str] = mapped_column(
        String(256), nullable=False, comment="模板名称"
    )
    description: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="模板说明"
    )
    dify_workflow_id: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="Dify 工作流 ID"
    )
    required_params: Mapped[dict | None] = mapped_column(
        JSON, nullable=True, comment="必填参数 (JSON Schema)"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, comment="是否启用"
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, default=0, comment="排序权重"
    )
