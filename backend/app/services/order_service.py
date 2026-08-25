"""Order and billing — subscriptions, payment, balance, transactions."""
import json
import random
import time
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.exceptions import BadRequestException, NotFoundException, PaymentException
from app.core.redis import redis_client
from app.models.order import (
    Order,
    OrderStatus,
    OrderType,
    PaymentMethod,
    SubscriptionPlan,
    Transaction,
    TransactionType,
    UserSubscription,
)

settings = get_settings()


def _payment_method_or_none(payment_method: str) -> PaymentMethod | None:
    if not payment_method:
        return None
    try:
        return PaymentMethod[payment_method.upper()]
    except KeyError as exc:
        raise BadRequestException("不支持的支付方式") from exc


def generate_order_no() -> str:
    """Generate a unique order number: LC + timestamp + random."""
    ts = int(time.time() * 1000)
    return f"LC{ts}{random.randint(1000, 9999)}"


# ==================== Subscriptions ====================


async def list_plans(db: AsyncSession, include_inactive: bool = False) -> list[SubscriptionPlan]:
    """List subscription plans, optionally including inactive ones."""
    query = select(SubscriptionPlan)
    if not include_inactive:
        query = query.where(SubscriptionPlan.is_active == True)
    query = query.order_by(SubscriptionPlan.id)
    result = await db.execute(query)
    return list(result.scalars().all())


async def create_plan(db: AsyncSession, **kwargs) -> SubscriptionPlan:
    """Create a new subscription plan (admin only)."""
    plan = SubscriptionPlan(**kwargs)
    db.add(plan)
    await db.flush()
    return plan


async def get_active_subscription(db: AsyncSession, user_id: int) -> UserSubscription | None:
    """Get the active subscription for a user."""
    result = await db.execute(
        select(UserSubscription).where(
            UserSubscription.user_id == user_id,
            UserSubscription.is_active == True,
            UserSubscription.end_date > datetime.now(timezone.utc),
        ).order_by(UserSubscription.created_at.desc(), UserSubscription.id.desc()).limit(1)
    )
    return result.scalar_one_or_none()


async def subscribe_to_plan(
    db: AsyncSession,
    user_id: int,
    plan_id: int,
    payment_method: str = "WECHAT",
) -> Order:
    """Create an order for a subscription plan."""
    plan = await db.get(SubscriptionPlan, plan_id)
    if plan is None or not plan.is_active:
        raise NotFoundException("套餐不存在或已下架")

    order = Order(
        order_no=generate_order_no(),
        user_id=user_id,
        order_type=OrderType.SUBSCRIPTION,
        amount=plan.price,
        status=OrderStatus.PENDING,
        payment_method=_payment_method_or_none(payment_method),
        subject=f"律智云-{plan.name}",
        expire_at=datetime.now(timezone.utc) + timedelta(minutes=30),
        extra_data=json.dumps({"plan_id": plan.id}),
    )
    db.add(order)
    await db.flush()

    # TODO: Generate payment QR code / redirect URL
    return order


async def process_payment_callback(
    db: AsyncSession,
    order_no: str,
    payment_method: str,
    payment_trade_no: str,
    paid_amount: Decimal | None = None,
) -> Order:
    """Handle payment success callback from WeChat/Alipay."""
    # Use Redis lock to prevent duplicate processing
    lock_key = f"lock:order:{order_no}"
    if not await redis_client.setnx(lock_key, 1):
        raise BadRequestException("订单正在处理中")

    try:
        await redis_client.expire(lock_key, 30)

        result = await db.execute(
            select(Order).where(Order.order_no == order_no)
        )
        order = result.scalar_one_or_none()
        if order is None:
            raise NotFoundException("订单不存在")
        if order.status != OrderStatus.PENDING:
            return order  # Already processed
        if paid_amount is not None and order.amount.quantize(Decimal("0.01")) != paid_amount.quantize(Decimal("0.01")):
            raise BadRequestException("支付金额与订单金额不一致")

        order.status = OrderStatus.PAID
        order.payment_method = _payment_method_or_none(payment_method)
        order.paid_at = datetime.now(timezone.utc)

        # Grant subscription
        if order.order_type == OrderType.SUBSCRIPTION:
            extra = json.loads(order.extra_data) if isinstance(order.extra_data, str) else (order.extra_data or {})
            plan_id = extra.get("plan_id")
            if plan_id:
                plan = await db.get(SubscriptionPlan, plan_id)
                if plan:
                    existing_result = await db.execute(
                        select(UserSubscription).where(
                            UserSubscription.user_id == order.user_id,
                            UserSubscription.is_active == True,
                        )
                    )
                    for existing_sub in existing_result.scalars().all():
                        existing_sub.is_active = False

                    sub = UserSubscription(
                        user_id=order.user_id,
                        plan_id=plan.id,
                        start_date=datetime.now(timezone.utc),
                        end_date=datetime.now(timezone.utc) + timedelta(days=plan.duration_days),
                        doc_gen_used=0,
                        case_used=0,
                        is_active=True,
                    )
                    db.add(sub)

        # Record transaction: RECHARGE adds money, others deduct
        txn_type = TransactionType.RECHARGE if order.order_type == OrderType.RECHARGE else TransactionType.CHARGE
        txn = Transaction(
            user_id=order.user_id,
            order_id=order.id,
            amount=order.amount,
            type=txn_type,
            balance_after=Decimal("0"),
            description=f"支付-{order.subject}",
            payment_trade_no=payment_trade_no,
        )
        db.add(txn)
        await db.flush()

        # Create payment notification
        from app.models.notification import Notification
        db.add(Notification(
            user_id=order.user_id,
            type="PAYMENT_RECEIVED",
            title="支付成功",
            content=f"您的订单 {order_no} 已支付成功，金额 ¥{order.amount}。",
            related_type="order",
            related_id=order.id,
        ))

        return order
    finally:
        await redis_client.delete(lock_key)


# ==================== Balance ====================


async def get_user_balance(db: AsyncSession, user_id: int) -> Decimal:
    """Get current balance for a user."""
    result = await db.execute(
        select(func.sum(
            func.if_(Transaction.type == TransactionType.RECHARGE, Transaction.amount, -Transaction.amount)
        )).where(Transaction.user_id == user_id)
    )
    total = result.scalar()
    return Decimal(str(total)) if total else Decimal("0")


async def recharge_balance(
    db: AsyncSession,
    user_id: int,
    amount: Decimal,
    payment_method: str = "WECHAT",
) -> Order:
    """Create a balance recharge order."""
    if amount <= 0:
        raise BadRequestException("充值金额必须大于0")

    order = Order(
        order_no=generate_order_no(),
        user_id=user_id,
        order_type=OrderType.RECHARGE,
        amount=amount,
        status=OrderStatus.PENDING,
        payment_method=_payment_method_or_none(payment_method),
        subject=f"律智云-余额充值{amount}元",
        expire_at=datetime.now(timezone.utc) + timedelta(minutes=30),
    )
    db.add(order)
    await db.flush()
    return order


# ==================== Transactions ====================


async def list_transactions(
    db: AsyncSession,
    user_id: int,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Transaction], int]:
    """List transactions for a user."""
    query = select(Transaction).where(Transaction.user_id == user_id)

    count_q = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar() or 0

    query = query.order_by(Transaction.created_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    return list(result.scalars().all()), total


async def cancel_expired_orders(db: AsyncSession) -> int:
    """Cancel orders that have expired (pending > 30 min). Returns count."""
    result = await db.execute(
        select(Order).where(
            Order.status == OrderStatus.PENDING,
            Order.expire_at < datetime.now(timezone.utc),
        )
    )
    orders = result.scalars().all()
    for order in orders:
        order.status = OrderStatus.EXPIRED
    await db.flush()
    return len(orders)
