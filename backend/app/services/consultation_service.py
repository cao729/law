"""Legal consultation — booking, privacy calls, pro bono flash sales."""
import asyncio
import random
from datetime import datetime

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException, NotFoundException, ConflictException
from app.core.redis import redis_client
from app.models.consultation import (
    ConsultationBooking,
    ConsultationStatus,
    ConsultationType,
)
from app.models.user import User


async def create_booking(
    db: AsyncSession,
    user_id: int,
    lawyer_id: int,
    type: str,
    desired_time: datetime | None = None,
    description: str | None = None,
) -> ConsultationBooking:
    """Create a consultation booking (paid or pro bono)."""
    booking = ConsultationBooking(
        user_id=user_id,
        lawyer_id=lawyer_id,
        type=ConsultationType[type],
        desired_time=desired_time,
        status=ConsultationStatus.PENDING_CONFIRM,
        description=description,
    )
    db.add(booking)
    await db.flush()

    # Notify lawyer (user_id for notification = users.id, not lawyer_profiles.id)
    from app.models.notification import Notification
    from app.models.lawyer import LawyerProfile
    lp_result = await db.execute(
        select(LawyerProfile.user_id).where(LawyerProfile.id == lawyer_id)
    )
    lp_user_id = lp_result.scalar_one_or_none()
    if lp_user_id:
        db.add(Notification(
            user_id=lp_user_id,
            type="CONSULTATION_NEW",
            title="新咨询预约",
            content=f"您有一条新的法律咨询预约，请及时处理。",
            related_type="consultation",
            related_id=booking.id,
        ))

    return booking


async def confirm_booking(db: AsyncSession, booking_id: int, lawyer_id: int) -> ConsultationBooking:
    """Lawyer confirms a booking."""
    booking = await db.get(ConsultationBooking, booking_id)
    if booking is None:
        raise NotFoundException("预约不存在")
    if booking.lawyer_id != lawyer_id:
        from app.core.exceptions import ForbiddenException
        raise ForbiddenException("无权操作")
    if booking.status != ConsultationStatus.PENDING_CONFIRM:
        raise BadRequestException("当前状态不可确认")

    booking.status = ConsultationStatus.ONGOING

    # For phone consultations, generate privacy number
    if booking.type == ConsultationType.PHONE:
        booking.privacy_number = f"95013{random.randint(10000, 99999)}"

    await db.flush()
    return booking


async def complete_booking(db: AsyncSession, booking_id: int, user_id: int) -> ConsultationBooking:
    """Mark a consultation as completed."""
    booking = await db.get(ConsultationBooking, booking_id)
    if booking is None:
        raise NotFoundException("预约不存在")
    if booking.user_id != user_id and booking.lawyer_id != user_id:
        from app.core.exceptions import ForbiddenException
        raise ForbiddenException("无权操作")
    if booking.status != ConsultationStatus.ONGOING:
        raise BadRequestException("当前状态不可完成")

    booking.status = ConsultationStatus.COMPLETED
    await db.flush()
    return booking


async def cancel_booking(
    db: AsyncSession,
    booking_id: int,
    user_id: int,
    reason: str = "",
) -> ConsultationBooking:
    """Cancel a consultation."""
    booking = await db.get(ConsultationBooking, booking_id)
    if booking is None:
        raise NotFoundException("预约不存在")
    booking.status = ConsultationStatus.CANCELED
    await db.flush()
    return booking


async def list_bookings(
    db: AsyncSession,
    user_id: int | None = None,
    lawyer_id: int | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[ConsultationBooking], int]:
    """List bookings for a user or lawyer."""
    query = select(ConsultationBooking)
    if user_id:
        query = query.where(ConsultationBooking.user_id == user_id)
    if lawyer_id:
        query = query.where(ConsultationBooking.lawyer_id == lawyer_id)
    if status:
        query = query.where(ConsultationBooking.status == status)

    count_q = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar() or 0

    query = query.order_by(ConsultationBooking.created_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    return list(result.scalars().all()), total


# ==================== Pro Bono Flash Sale ====================


PRO_BONO_STOCK_KEY = "pro_bono:stock:{activity_id}"
PRO_BONO_LOCK_KEY = "lock:seckill:{activity_id}"


async def init_pro_bono_activity(db: AsyncSession, activity_id: str, total_seats: int) -> None:
    """Initialize pro bono flash sale stock."""
    await redis_client.set(PRO_BONO_STOCK_KEY.format(activity_id=activity_id), total_seats)


async def flash_seize_pro_bono(
    db: AsyncSession,
    user_id: int,
    activity_id: str,
) -> bool:
    """Seize a free consultation seat using Redis distributed lock to prevent overselling."""
    stock_key = PRO_BONO_STOCK_KEY.format(activity_id=activity_id)
    lock_key = PRO_BONO_LOCK_KEY.format(activity_id=activity_id)

    # Distributed lock
    lock = await redis_client.setnx(lock_key, 1)
    if not lock:
        raise BadRequestException("系统繁忙，请稍后重试")

    try:
        await redis_client.expire(lock_key, 10)
        stock = await redis_client.get(stock_key)
        if stock is None or int(stock) <= 0:
            return False

        # Decrement stock atomically
        remaining = await redis_client.decr(stock_key)
        if remaining < 0:
            await redis_client.incr(stock_key)  # rollback
            return False

        # Create pro bono booking
        booking = ConsultationBooking(
            user_id=user_id,
            lawyer_id=0,  # Will be assigned later by matching
            type=ConsultationType.TEXT,
            status=ConsultationStatus.PENDING_CONFIRM,
            is_pro_bono=True,
            description=f"义诊秒杀 - 活动{activity_id}",
        )
        db.add(booking)
        await db.flush()

        return True
    finally:
        await redis_client.delete(lock_key)
