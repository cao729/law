"""Admin service — user management, lawyer verification review."""
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.core.exceptions import NotFoundException
from app.models.user import User, UserRole
from app.models.lawyer import LawyerProfile, LawFirm, VerifyStatus


async def list_users(db: AsyncSession, role: str | None = None, page: int = 1, page_size: int = 20):
    query = select(User).options(selectinload(User.lawyer_profile))
    if role: query = query.where(User.role == role)
    count = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar() or 0
    query = query.order_by(User.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    return list(result.scalars().all()), count


async def review_lawyer_verification(
    db: AsyncSession, lawyer_id: int, approve: bool, reject_reason: str = ""
) -> LawyerProfile:
    profile = await db.get(LawyerProfile, lawyer_id)
    if profile is None: raise NotFoundException("律师不存在")
    profile.verify_status = VerifyStatus.APPROVED if approve else VerifyStatus.REJECTED
    if not approve: profile.reject_reason = reject_reason
    await db.flush()
    return profile


async def list_lawyer_verifications(
    db: AsyncSession, status: str | None = None, page: int = 1, page_size: int = 20
):
    query = select(LawyerProfile).options(selectinload(LawyerProfile.user), selectinload(LawyerProfile.firm))
    if status: query = query.where(LawyerProfile.verify_status == status)
    count = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar() or 0
    query = query.order_by(LawyerProfile.updated_at.desc()).offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    return list(result.scalars().all()), count


async def review_firm(db: AsyncSession, firm_id: int, approve: bool, reason: str = "") -> LawFirm:
    firm = await db.get(LawFirm, firm_id)
    if firm is None: raise NotFoundException("律所不存在")
    firm.verify_status = VerifyStatus.APPROVED if approve else VerifyStatus.REJECTED
    if not approve: firm.reject_reason = reason
    await db.flush()
    return firm
