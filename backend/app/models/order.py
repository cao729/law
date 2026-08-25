"""Subscription plans, orders, transactions, and billing models."""
from datetime import datetime
from decimal import Decimal
from enum import Enum

from sqlalchemy import (
    Boolean, DateTime, Enum as SAEnum, ForeignKey, Integer,
    Numeric, String, Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, IntPKMixin


class OrderType(str, Enum):
    SUBSCRIPTION = "SUBSCRIPTION"    # 套餐购买
    RECHARGE = "RECHARGE"           # 余额充值
    CONSULTATION = "CONSULTATION"   # 咨询费
    DOCUMENT = "DOCUMENT"           # 文书生成消耗


class OrderStatus(str, Enum):
    PENDING = "PENDING"     # 待支付
    PAID = "PAID"           # 已支付
    CANCELLED = "CANCELLED" # 已取消
    EXPIRED = "EXPIRED"     # 已过期
    REFUNDED = "REFUNDED"   # 已退款


class PaymentMethod(str, Enum):
    WECHAT = "WECHAT"
    ALIPAY = "ALIPAY"
    BALANCE = "BALANCE"  # 余额支付


class TransactionType(str, Enum):
    CHARGE = "CHARGE"    # 扣费
    REFUND = "REFUND"    # 退款
    RECHARGE = "RECHARGE"  # 充值


class SubscriptionPlan(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "subscription_plans"

    name: Mapped[str] = mapped_column(String(128), nullable=False, comment="套餐名称")
    tier: Mapped[str] = mapped_column(
        String(32), nullable=False, comment="套餐等级: BASIC/PRO/ENTERPRISE"
    )
    price: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, comment="价格"
    )
    original_price: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2), nullable=True, comment="原价"
    )
    doc_gen_limit: Mapped[int] = mapped_column(Integer, default=0, comment="文书生成次数")
    case_limit: Mapped[int] = mapped_column(Integer, default=0, comment="案件容量")
    member_limit: Mapped[int] = mapped_column(Integer, default=1, comment="协作人数")
    duration_days: Mapped[int] = mapped_column(Integer, default=365, comment="有效天数")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否上架")
    description: Mapped[str | None] = mapped_column(Text, nullable=True, comment="套餐描述")
    features: Mapped[dict | None] = mapped_column(
        Text, nullable=True, comment="权益清单JSON"
    )


class UserSubscription(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "user_subscriptions"

    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False, index=True
    )
    plan_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("subscription_plans.id"), nullable=False
    )
    start_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    end_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    doc_gen_used: Mapped[int] = mapped_column(Integer, default=0, comment="已用文书生成次数")
    case_used: Mapped[int] = mapped_column(Integer, default=0, comment="已用案件数")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Order(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "orders"

    order_no: Mapped[str] = mapped_column(
        String(32), unique=True, nullable=False, index=True, comment="订单号"
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False, index=True
    )
    order_type: Mapped[OrderType] = mapped_column(
        SAEnum(OrderType), nullable=False, comment="订单类型"
    )
    amount: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, comment="金额"
    )
    status: Mapped[OrderStatus] = mapped_column(
        SAEnum(OrderStatus), default=OrderStatus.PENDING, comment="订单状态"
    )
    payment_method: Mapped[PaymentMethod | None] = mapped_column(
        SAEnum(PaymentMethod), nullable=True, comment="支付方式"
    )
    paid_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="支付时间"
    )
    expire_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, comment="过期时间(创建后30分钟)"
    )
    subject: Mapped[str] = mapped_column(
        String(256), nullable=False, comment="商品描述"
    )
    extra_data: Mapped[dict | None] = mapped_column(
        Text, nullable=True, comment="扩展数据JSON"
    )


class Transaction(Base, IntPKMixin, TimestampMixin):
    __tablename__ = "transactions"

    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False, index=True
    )
    order_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("orders.id"), nullable=True
    )
    amount: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, comment="金额"
    )
    type: Mapped[TransactionType] = mapped_column(
        SAEnum(TransactionType), nullable=False, comment="交易类型"
    )
    balance_after: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=0, comment="交易后余额"
    )
    description: Mapped[str] = mapped_column(
        String(256), nullable=False, comment="交易说明"
    )
    payment_trade_no: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="支付平台交易号"
    )
