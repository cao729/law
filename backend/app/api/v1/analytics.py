"""Analytics API — lawyer dashboard stats, growth tasks."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_current_lawyer_id, get_db, require_subscription
from app.schemas.common import APIResponse
from app.services import analytics_service

router = APIRouter()


@router.get("/dashboard", response_model=APIResponse[dict])
async def dashboard_stats(lawyer_id: int = Depends(get_current_lawyer_id),
                          db: AsyncSession = Depends(get_db)):
    stats = await analytics_service.get_lawyer_dashboard_stats(db, lawyer_id)
    return APIResponse(data=stats)


@router.get("/lawyer-stats", response_model=APIResponse[dict])
async def lawyer_analytics(lawyer_id: int = Depends(get_current_lawyer_id),
                           db: AsyncSession = Depends(get_db)):
    data = await analytics_service.get_lawyer_analytics(db, lawyer_id)
    return APIResponse(data=data)


@router.get("/growth-tasks", response_model=APIResponse[list])
async def growth_tasks(lawyer_id: int = Depends(get_current_lawyer_id),
                       db: AsyncSession = Depends(get_db)):
    tasks = await analytics_service.get_growth_tasks(db, lawyer_id)
    return APIResponse(data=tasks)


@router.get("/case-analysis", response_model=APIResponse[dict])
async def case_analysis(lawyer_id: int = Depends(get_current_lawyer_id),
                          db: AsyncSession = Depends(get_db)):
    """Analyze all cases for the lawyer: win rate, avg duration, type distribution."""
    from app.models.case import Case, CaseStatus
    from sqlalchemy import select, func
    from datetime import datetime

    # Case type distribution
    type_result = await db.execute(
        select(Case.cause_of_action, func.count(Case.id))
        .where(Case.lawyer_id == lawyer_id)
        .group_by(Case.cause_of_action)
    )
    type_dist = {row[0] or "其他": row[1] for row in type_result}

    # Status breakdown
    status_result = await db.execute(
        select(Case.status, func.count(Case.id))
        .where(Case.lawyer_id == lawyer_id)
        .group_by(Case.status)
    )
    status_dist = {row[0].value: row[1] for row in status_result}

    # Total and closed counts
    total = sum(status_dist.values())
    closed = status_dist.get("CLOSED", 0) + status_dist.get("ARCHIVED", 0)
    active = status_dist.get("ACTIVE", 0)

    # Average case duration (for closed cases)
    duration_result = await db.execute(
        select(func.avg(
            func.datediff(Case.updated_at, Case.created_at)
        )).where(
            Case.lawyer_id == lawyer_id,
            Case.status.in_([CaseStatus.CLOSED, CaseStatus.ARCHIVED])
        )
    )
    avg_days = round(float(duration_result.scalar() or 0), 1)

    return APIResponse(data={
        "total_cases": total,
        "active_cases": active,
        "closed_cases": closed,
        "close_rate": round(closed / total * 100, 1) if total > 0 else 0,
        "avg_duration_days": avg_days,
        "type_distribution": type_dist,
        "status_distribution": status_dist,
    })
