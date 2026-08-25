"""Immutable audit log for compliance — all CRUD operations are logged."""
from sqlalchemy import ForeignKey, Integer, String, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, IntPKMixin


class AuditLog(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "audit_logs"

    operator_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False, index=True, comment="操作者ID"
    )
    action: Mapped[str] = mapped_column(
        String(32), nullable=False, comment="操作: CREATE/UPDATE/DELETE/VIEW"
    )
    target_type: Mapped[str] = mapped_column(
        String(64), nullable=False, comment="操作对象类型: case/document/user"
    )
    target_id: Mapped[str] = mapped_column(
        String(64), nullable=False, comment="操作对象ID"
    )
    before_snapshot: Mapped[dict | None] = mapped_column(
        JSON, nullable=True, comment="修改前快照"
    )
    after_snapshot: Mapped[dict | None] = mapped_column(
        JSON, nullable=True, comment="修改后快照"
    )
    ip_address: Mapped[str | None] = mapped_column(
        String(45), nullable=True, comment="操作IP地址"
    )
    user_agent: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="User-Agent"
    )
    daily_summary_hash: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="每日摘要签名(防篡改)"
    )
    request_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="请求追踪ID"
    )
