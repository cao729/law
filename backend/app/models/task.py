"""Team task assignment and case discussion models."""
from datetime import datetime
from enum import Enum

from sqlalchemy import (
    Boolean, DateTime, Enum as SAEnum, ForeignKey, Integer, String, Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, IntPKMixin


class TaskStatus(str, Enum):
    TODO = "TODO"
    IN_PROGRESS = "IN_PROGRESS"
    SUBMITTED = "SUBMITTED"
    DONE = "DONE"


class Task(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "tasks"

    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cases.id", ondelete="CASCADE"), nullable=False
    )
    assigner_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False, comment="指派者"
    )
    assignee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False, comment="被指派者"
    )
    title: Mapped[str] = mapped_column(
        String(256), nullable=False, comment="任务标题"
    )
    description: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="任务描述"
    )
    task_type: Mapped[str] = mapped_column(
        String(32), nullable=False, comment="任务类型: DOC_EDIT/EVIDENCE/TRACK_NODE/OTHER"
    )
    status: Mapped[TaskStatus] = mapped_column(
        SAEnum(TaskStatus), default=TaskStatus.TODO, comment="任务状态"
    )
    deadline: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="截止时间"
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="完成时间"
    )


class CaseDiscussion(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "case_discussions"

    case_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("cases.id", ondelete="SET NULL"), nullable=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False, comment="发言者"
    )
    content: Mapped[str] = mapped_column(
        Text, nullable=False, comment="讨论内容"
    )
    mentioned_user_ids: Mapped[dict | None] = mapped_column(
        Text, nullable=True, comment="@提醒的用户ID列表(JSON)"
    )
    # Permanent record — no delete, only soft-delete via is_hidden
    is_hidden: Mapped[bool] = mapped_column(
        Boolean, default=False, comment="是否隐藏(软删除)"
    )
