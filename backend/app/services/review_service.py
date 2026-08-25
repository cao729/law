"""Rating and reputation system — post-consultation reviews and smart tags."""
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException, NotFoundException
from app.models.consultation import ConsultationBooking, ConsultationStatus
from app.models.review import Review, LawyerTag
from app.models.lawyer import LawyerProfile


async def create_review(
    db: AsyncSession,
    user_id: int,
    lawyer_id: int,
    booking_id: int,
    rating_professional: int,
    rating_speed: int,
    rating_attitude: int,
    comment: str | None = None,
    is_anonymous: bool = False,
) -> Review:
    """Create a review after a completed consultation."""
    # Validate booking
    booking = await db.get(ConsultationBooking, booking_id)
    if booking is None or booking.user_id != user_id:
        raise NotFoundException("咨询记录不存在")
    if booking.status != ConsultationStatus.COMPLETED:
        raise BadRequestException("仅可对已完成的咨询进行评价")

    # Check for existing review
    result = await db.execute(
        select(Review).where(Review.booking_id == booking_id)
    )
    if result.scalar_one_or_none():
        raise BadRequestException("已对该咨询进行过评价")

    review = Review(
        booking_id=booking_id,
        user_id=user_id,
        lawyer_id=lawyer_id,
        rating_professional=rating_professional,
        rating_speed=rating_speed,
        rating_attitude=rating_attitude,
        comment=comment,
        is_anonymous=is_anonymous,
    )
    db.add(review)
    await db.flush()
    return review


async def get_lawyer_reviews(
    db: AsyncSession,
    lawyer_id: int,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Review], dict]:
    """Get reviews for a lawyer with aggregate stats."""
    query = select(Review).where(Review.lawyer_id == lawyer_id)

    count_q = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar() or 0

    # Aggregate stats
    stats_result = await db.execute(
        select(
            func.count(Review.id).label("count"),
            func.avg(Review.rating_professional).label("avg_prof"),
            func.avg(Review.rating_speed).label("avg_speed"),
            func.avg(Review.rating_attitude).label("avg_att"),
        ).where(Review.lawyer_id == lawyer_id)
    )
    row = stats_result.one()
    stats = {
        "total_reviews": row.count or 0,
        "avg_professional": round(float(row.avg_prof or 0), 1),
        "avg_speed": round(float(row.avg_speed or 0), 1),
        "avg_attitude": round(float(row.avg_att or 0), 1),
        "overall": round(float(
            (row.avg_prof or 0) + (row.avg_speed or 0) + (row.avg_att or 0)
        ) / 3, 1),
    }

    query = query.order_by(Review.created_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    items = list(result.scalars().all())

    # Decorate items (hide username if anonymous)
    decorated = []
    for r in items:
        decorated.append({
            "id": r.id,
            "rating_professional": r.rating_professional,
            "rating_speed": r.rating_speed,
            "rating_attitude": r.rating_attitude,
            "comment": r.comment,
            "is_anonymous": r.is_anonymous,
            "display_name": "匿名用户" if r.is_anonymous else f"用户{r.user_id}",
            "created_at": r.created_at.isoformat(),
        })

    return decorated, stats


# ==================== Lawyer Tags ====================


async def get_lawyer_tags(db: AsyncSession, lawyer_id: int) -> list[LawyerTag]:
    """Get current smart tags for a lawyer."""
    result = await db.execute(
        select(LawyerTag).where(LawyerTag.lawyer_id == lawyer_id)
    )
    return list(result.scalars().all())


async def recalculate_tags(db: AsyncSession, lawyer_id: int) -> list[LawyerTag]:
    """Recalculate smart tags based on case data and reviews."""
    # Get review stats
    stats_result = await db.execute(
        select(
            func.count(Review.id),
            func.avg(
                (Review.rating_professional + Review.rating_speed + Review.rating_attitude) / 3.0
            ),
        ).where(Review.lawyer_id == lawyer_id)
    )
    count, avg_rating = stats_result.one()

    # Clear old auto tags
    await db.execute(
        select(LawyerTag).where(
            LawyerTag.lawyer_id == lawyer_id,
            LawyerTag.source == "AUTO",
        )
    )
    old_tags = (await db.execute(
        select(LawyerTag).where(
            LawyerTag.lawyer_id == lawyer_id,
            LawyerTag.source == "AUTO",
        )
    )).scalars().all()
    for t in old_tags:
        await db.delete(t)

    # Get lawyer specialties
    lp_result = await db.execute(select(LawyerProfile).where(LawyerProfile.id == lawyer_id))
    profile = lp_result.scalar_one_or_none()

    # Generate tags
    tags = []

    # 1. Specialty-based tags
    if profile and profile.specialties:
        for sp in profile.specialties[:3]:
            if sp in ["婚姻家事", "刑事辩护", "合同纠纷", "劳动仲裁", "交通事故", "知识产权", "公司法务", "房产纠纷", "金融证券", "行政诉讼"]:
                tags.append(LawyerTag(lawyer_id=lawyer_id, tag_name=f"{sp}专家", tag_category="expertise", score=4.5))

    # 2. Experience-based tag
    if profile and profile.practice_years >= 10:
        tags.append(LawyerTag(lawyer_id=lawyer_id, tag_name="资深律师", tag_category="experience", score=4.5))
    elif profile and profile.practice_years >= 5:
        tags.append(LawyerTag(lawyer_id=lawyer_id, tag_name="经验丰富", tag_category="experience", score=4.0))

    # 3. Rating-based tags
    if count and count >= 10 and avg_rating and avg_rating >= 4.5:
        tags.append(LawyerTag(lawyer_id=lawyer_id, tag_name="极受好评", tag_category="rating", score=avg_rating))
    if count and count >= 5 and avg_rating and avg_rating >= 4.0:
        tags.append(LawyerTag(lawyer_id=lawyer_id, tag_name="服务优质", tag_category="rating", score=avg_rating))

    # 4. Default tags for all lawyers
    tags.append(LawyerTag(lawyer_id=lawyer_id, tag_name="认证律师", tag_category="identity", score=4.5))

    for tag in tags:
        db.add(tag)
    await db.flush()
    return tags
