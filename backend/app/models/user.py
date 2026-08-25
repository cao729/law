"""User model — the central identity table for all roles."""
from enum import Enum

from sqlalchemy import Boolean, Enum as SAEnum, String, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, IntPKMixin


class UserRole(str, Enum):
    USER = "USER"           # 普通用户
    LAWYER = "LAWYER"       # 律师
    ADMIN = "ADMIN"         # 管理员


class User(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "users"

    phone: Mapped[str] = mapped_column(
        String(11), unique=True, nullable=False, index=True, comment="手机号"
    )
    password_hash: Mapped[str] = mapped_column(
        String(128), nullable=False, comment="密码哈希"
    )
    role: Mapped[UserRole] = mapped_column(
        SAEnum(UserRole), default=UserRole.USER, nullable=False, comment="用户角色"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False, comment="是否激活"
    )
    avatar_url: Mapped[str | None] = mapped_column(
        String(512), nullable=True, comment="头像URL"
    )
    email: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="邮箱"
    )

    # Relationships
    lawyer_profile: Mapped["LawyerProfile | None"] = relationship(
        "LawyerProfile", back_populates="user", uselist=False, lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<User(id={self.id}, phone={self.phone}, role={self.role})>"
