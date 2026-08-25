"""Lawyer profile, verification, law firm, and third-party link services."""
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import BadRequestException, ConflictException, NotFoundException
from app.models.lawyer import (
    LawFirm,
    LawyerProfile,
    LawyerType,
    ThirdPartyLink,
    VerifyStatus,
)
from app.models.review import Review
from app.models.user import User


def _demo_mode() -> bool:
    """Check if demo mode is enabled."""
    from app.config import get_settings
    return get_settings().DEMO_MODE


async def get_lawyer_profile(db: AsyncSession, user_id: int) -> LawyerProfile | None:
    """Get or create a lawyer profile for a user."""
    result = await db.execute(
        select(LawyerProfile)
        .options(
            selectinload(LawyerProfile.firm),
            selectinload(LawyerProfile.third_party_links),
        )
        .where(LawyerProfile.user_id == user_id)
    )
    profile = result.scalar_one_or_none()

    if profile is None:
        # Auto-create lawyer profile on first access
        user = await db.get(User, user_id)
        if user is None:
            raise NotFoundException("用户不存在")
        profile = LawyerProfile(user_id=user_id)
        db.add(profile)
        await db.flush()

    return profile


async def submit_verification(
    db: AsyncSession,
    user_id: int,
    real_name: str,
    cert_number: str,
    id_card_front: str = "",
    id_card_back: str = "",
    license_photo: str = "",
    practice_years: int = 0,
    specialties: list | None = None,
) -> LawyerProfile:
    """Submit lawyer real-name verification documents."""
    profile = await get_lawyer_profile(db, user_id)

    if profile.verify_status == VerifyStatus.APPROVED:
        raise BadRequestException("已完成认证，无需重复提交")

    # Check duplicate cert_number
    result = await db.execute(
        select(LawyerProfile).where(
            LawyerProfile.cert_number == cert_number,
            LawyerProfile.id != profile.id,
        )
    )
    if result.scalar_one_or_none():
        raise ConflictException("该执业证号已被其他律师使用")

    profile.real_name = real_name
    profile.cert_number = cert_number
    profile.id_card_front = id_card_front
    profile.id_card_back = id_card_back
    profile.license_photo = license_photo
    if practice_years:
        profile.practice_years = practice_years
    if specialties:
        profile.specialties = specialties

    # Demo 模式：自动通过认证
    if _demo_mode():
        profile.verify_status = VerifyStatus.APPROVED
    else:
        profile.verify_status = VerifyStatus.REVIEWING

    await db.flush()
    return profile


async def update_lawyer_profile(
    db: AsyncSession,
    user_id: int,
    **kwargs,
) -> LawyerProfile:
    """Update lawyer public profile fields."""
    profile = await get_lawyer_profile(db, user_id)

    allowed = [
        "real_name", "practice_years", "specialties", "lawyer_type",
        "homepage_phone_public", "bio", "representative_cases", "avatar_url", "firm_id",
    ]
    for key in allowed:
        if key in kwargs and kwargs[key] is not None:
            setattr(profile, key, kwargs[key])

    await db.flush()
    return profile


async def get_lawyer_homepage(db: AsyncSession, lawyer_id: int) -> dict:
    """Get public lawyer homepage data with ratings and tags."""
    result = await db.execute(
        select(LawyerProfile)
        .options(
            selectinload(LawyerProfile.firm),
            selectinload(LawyerProfile.third_party_links),
        )
        .where(LawyerProfile.id == lawyer_id)
    )
    profile = result.scalar_one_or_none()
    if profile is None:
        raise NotFoundException("律师不存在")

    # Get review stats
    review_stats = await db.execute(
        select(
            func.count(Review.id).label("count"),
            func.avg(
                (Review.rating_professional +
                 Review.rating_speed +
                 Review.rating_attitude) / 3.0
            ).label("avg_rating"),
        ).where(Review.lawyer_id == lawyer_id)
    )
    stats = review_stats.one()

    return {
        "id": profile.id,
        "real_name": profile.real_name,
        "avatar_url": profile.avatar_url,
        "practice_years": profile.practice_years,
        "specialties": profile.specialties,
        "lawyer_type": profile.lawyer_type.value if profile.lawyer_type else None,
        "verify_status": profile.verify_status.value,
        "homepage_phone_public": profile.homepage_phone_public,
        "bio": profile.bio,
        "representative_cases": profile.representative_cases,
        "firm_name": profile.firm.name if profile.firm else None,
        "third_party_data": [
            {
                "platform": link.platform_type,
                "cases_count": link.scraped_cases_count,
                "years": link.scraped_years,
            }
            for link in (profile.third_party_links or [])
        ],
        "review_count": stats.count or 0,
        "avg_rating": round(float(stats.avg_rating), 1) if stats.avg_rating else None,
    }


# --- Law Firm Services ---


async def register_law_firm(
    db: AsyncSession,
    user_id: int,
    name: str,
    license_photo: str,
    credit_code: str,
    address: str | None = None,
    contact_phone: str | None = None,
) -> LawFirm:
    """Register a new law firm (by a lawyer)."""
    # Check duplicate credit code
    result = await db.execute(
        select(LawFirm).where(LawFirm.credit_code == credit_code)
    )
    if result.scalar_one_or_none():
        raise ConflictException("该统一社会信用代码已被注册")

    firm = LawFirm(
        name=name,
        license_photo=license_photo,
        credit_code=credit_code,
        address=address,
        contact_phone=contact_phone,
        verify_status=VerifyStatus.APPROVED if _demo_mode() else VerifyStatus.REVIEWING,
    )
    db.add(firm)
    await db.flush()

    # Auto-join the lawyer to this firm as admin
    profile = await get_lawyer_profile(db, user_id)
    profile.firm_id = firm.id
    profile.lawyer_type = LawyerType.FIRM_TEAM
    await db.flush()

    return firm


async def join_law_firm(db: AsyncSession, user_id: int, firm_id: int) -> LawyerProfile:
    """Individual lawyer applies to join an approved law firm."""
    firm = await db.get(LawFirm, firm_id)
    if firm is None:
        raise NotFoundException("律所不存在")
    if firm.verify_status != VerifyStatus.APPROVED:
        raise BadRequestException("该律所尚未通过认证")

    profile = await get_lawyer_profile(db, user_id)
    if profile.firm_id:
        raise BadRequestException("您已加入其他律所，请先退出")

    profile.firm_id = firm_id
    profile.lawyer_type = LawyerType.FIRM_TEAM
    await db.flush()
    return profile


async def approve_firm_member(
    db: AsyncSession,
    firm_id: int,
    member_id: int,
    approve: bool,
) -> None:
    """Approve or reject a member application to the firm."""
    result = await db.execute(
        select(LawyerProfile).where(
            LawyerProfile.id == member_id,
            LawyerProfile.firm_id == firm_id,
        )
    )
    member = result.scalar_one_or_none()
    if member is None:
        raise NotFoundException("成员不存在或不在该律所")

    if not approve:
        member.firm_id = None
        member.lawyer_type = LawyerType.INDIVIDUAL
    await db.flush()


async def remove_firm_member(db: AsyncSession, firm_id: int, member_id: int) -> None:
    """Remove a member from the law firm."""
    result = await db.execute(
        select(LawyerProfile).where(
            LawyerProfile.id == member_id,
            LawyerProfile.firm_id == firm_id,
        )
    )
    member = result.scalar_one_or_none()
    if member is None:
        raise NotFoundException("成员不存在")

    member.firm_id = None
    member.lawyer_type = LawyerType.INDIVIDUAL
    await db.flush()


# --- Third-Party Links ---


async def add_third_party_link(
    db: AsyncSession,
    lawyer_id: int,
    platform_type: str,
    url: str,
) -> ThirdPartyLink:
    """Add a third-party profile link (Wusong, Beida Fabao, etc.)."""
    result = await db.execute(
        select(ThirdPartyLink).where(
            ThirdPartyLink.lawyer_id == lawyer_id,
            ThirdPartyLink.platform_type == platform_type,
        )
    )
    existing = result.scalar_one_or_none()
    if existing:
        existing.url = url
        await db.flush()
        return existing

    link = ThirdPartyLink(lawyer_id=lawyer_id, platform_type=platform_type, url=url)
    db.add(link)
    await db.flush()
    return link
