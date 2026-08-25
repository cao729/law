"""Operations growth & analytics — lawyer dashboard stats, growth tasks, user behavior."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.case import Case, CaseStatus
from app.models.consultation import ConsultationBooking, ConsultationStatus
from app.models.document import Document, DocumentStatus
from app.models.lawyer import LawyerProfile
from app.models.review import Review


async def get_lawyer_dashboard_stats(db: AsyncSession, lawyer_id: int) -> dict:
    """Get data card stats for the lawyer dashboard."""
    now = datetime.now(timezone.utc)

    # Active cases count
    active_cases = await db.execute(
        select(func.count(Case.id)).where(
            Case.lawyer_id == lawyer_id,
            Case.status == CaseStatus.ACTIVE,
        )
    )

    # Pending consultation bookings
    pending_consults = await db.execute(
        select(func.count(ConsultationBooking.id)).where(
            ConsultationBooking.lawyer_id == lawyer_id,
            ConsultationBooking.status == ConsultationStatus.PENDING_CONFIRM,
        )
    )

    # Draft documents
    draft_docs = await db.execute(
        select(func.count(Document.id)).where(
            Document.user_id == lawyer_id,
            Document.status == DocumentStatus.DRAFT,
        )
    )

    # Today's deadlines
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    tomorrow = today + timedelta(days=1)
    from app.models.case import CaseTimelineNode
    today_deadlines = await db.execute(
        select(func.count(CaseTimelineNode.id))
        .join(Case, Case.id == CaseTimelineNode.case_id)
        .where(
            Case.lawyer_id == lawyer_id,
            Case.status == CaseStatus.ACTIVE,
            CaseTimelineNode.scheduled_date.between(today.date(), tomorrow.date()),
            CaseTimelineNode.actual_date.is_(None),
        )
    )

    return {
        "active_cases": active_cases.scalar() or 0,
        "pending_consultations": pending_consults.scalar() or 0,
        "draft_documents": draft_docs.scalar() or 0,
        "today_deadlines": today_deadlines.scalar() or 0,
    }


async def get_lawyer_analytics(db: AsyncSession, lawyer_id: int) -> dict:
    """Get detailed analytics for a lawyer."""
    # Case stats by type
    case_stats = await db.execute(
        select(
            Case.cause_of_action,
            func.count(Case.id),
        )
        .where(Case.lawyer_id == lawyer_id)
        .group_by(Case.cause_of_action)
    )
    case_by_type = {row[0] or "其他": row[1] for row in case_stats}

    # Consultation conversion
    total_bookings = await db.execute(
        select(func.count(ConsultationBooking.id)).where(
            ConsultationBooking.lawyer_id == lawyer_id
        )
    )
    completed_bookings = await db.execute(
        select(func.count(ConsultationBooking.id)).where(
            ConsultationBooking.lawyer_id == lawyer_id,
            ConsultationBooking.status == ConsultationStatus.COMPLETED,
        )
    )
    total = total_bookings.scalar() or 0

    # Review stats
    review_stats = await db.execute(
        select(
            func.count(Review.id),
            func.avg(
                (Review.rating_professional + Review.rating_speed + Review.rating_attitude) / 3.0
            ),
        ).where(Review.lawyer_id == lawyer_id)
    )
    rc, ra = review_stats.one()

    completed_count = completed_bookings.scalar() or 0

    return {
        "cases_by_type": case_by_type,
        "total_bookings": total,
        "completed_bookings": completed_count,
        "conversion_rate": round(completed_count / total * 100, 1) if total else 0,
        "review_count": rc or 0,
        "avg_rating": round(float(ra or 0), 1),
    }


async def get_growth_tasks(db: AsyncSession, lawyer_id: int) -> list[dict]:
    """Get growth tasks for a new lawyer."""
    profile_result = await db.execute(
        select(LawyerProfile).where(LawyerProfile.id == lawyer_id)
    )
    profile = profile_result.scalar_one_or_none()
    if profile is None:
        return []

    tasks = [
        {"id": "profile", "name": "完成个人资料", "done": bool(profile.real_name and profile.bio),
         "reward": "首页推荐展示3天"},
        {"id": "verify", "name": "上传执业证通过认证", "done": profile.verify_status.value == "APPROVED",
         "reward": "金色认证标识"},
        {"id": "cases", "name": "发布3个历史案例",
         "done": (profile.representative_cases and len(profile.representative_cases) >= 3) if profile.representative_cases else False,
         "reward": "案例展示位"},
        {"id": "first_consult", "name": "完成首单咨询",
         "done": bool((await db.execute(
             select(func.count(ConsultationBooking.id)).where(
                 ConsultationBooking.lawyer_id == lawyer_id,
                 ConsultationBooking.status == ConsultationStatus.COMPLETED,
             )
         )).scalar() or 0 > 0),
         "reward": "搜索优先排序"},
    ]

    return tasks
