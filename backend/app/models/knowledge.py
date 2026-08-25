"""Knowledge base models: regulations (法规) and case laws (判例)."""
from datetime import date

from sqlalchemy import Date, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, IntPKMixin


class Regulation(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "regulations"

    title: Mapped[str] = mapped_column(
        String(512), nullable=False, index=True, comment="法规标题"
    )
    issuing_authority: Mapped[str | None] = mapped_column(
        String(256), nullable=True, comment="发布机关"
    )
    document_number: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="文号"
    )
    publish_date: Mapped[date | None] = mapped_column(
        Date, nullable=True, comment="发布日期"
    )
    effective_date: Mapped[date | None] = mapped_column(
        Date, nullable=True, comment="生效日期"
    )
    category: Mapped[str | None] = mapped_column(
        String(64), nullable=True, index=True, comment="法规分类"
    )
    content: Mapped[str] = mapped_column(
        Text, nullable=False, comment="法规全文"
    )
    status: Mapped[str] = mapped_column(
        String(32), default="CURRENT", comment="状态: CURRENT/AMENDED/REPEALED"
    )
    source_url: Mapped[str | None] = mapped_column(
        String(512), nullable=True, comment="来源URL"
    )


class CaseLaw(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "case_laws"

    title: Mapped[str] = mapped_column(
        String(512), nullable=False, index=True, comment="案例标题"
    )
    court: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="审理法院"
    )
    court_level: Mapped[str | None] = mapped_column(
        String(32), nullable=True, index=True, comment="法院层级: SUPREME/HIGH/MIDDLE/BASIC"
    )
    case_number: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="案号"
    )
    cause_of_action: Mapped[str | None] = mapped_column(
        String(128), nullable=True, index=True, comment="案由"
    )
    judgment_date: Mapped[date | None] = mapped_column(
        Date, nullable=True, comment="裁判日期"
    )
    content: Mapped[str] = mapped_column(
        Text, nullable=False, comment="裁判全文"
    )
    province: Mapped[str | None] = mapped_column(
        String(64), nullable=True, index=True, comment="省份"
    )
    year: Mapped[int | None] = mapped_column(
        Integer, nullable=True, index=True, comment="年份"
    )
    case_type: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="案件类型: 民事/刑事/行政"
    )
    is_guiding: Mapped[bool] = mapped_column(
        default=False, comment="是否指导性案例"
    )
    source_url: Mapped[str | None] = mapped_column(
        String(512), nullable=True, comment="来源URL"
    )
    embedding_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="ES 向量文档 ID"
    )
