"""Lawyer profile, verification, law firm, and third-party link endpoints."""
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, get_current_lawyer, get_db
from app.models.user import User
from app.models.lawyer import LawyerProfile, LawFirm, VerifyStatus
from app.models.review import Review
from app.schemas.common import APIResponse
from app.schemas.lawyer import (
    ApproveMemberRequest,
    JoinFirmRequest,
    LawyerAuthSubmitRequest,
    LawyerProfileUpdateRequest,
    LawFirmRegisterRequest,
    ThirdPartyLinkRequest,
)
from app.services import lawyer_service

router = APIRouter()


# ==================== Public Lawyer Listing ====================

@router.get("", response_model=APIResponse[dict])
async def list_lawyers(
    keyword: Optional[str] = Query(default=None, description="搜索关键词"),
    specialty: Optional[str] = Query(default=None, description="擅长领域"),
    sort_by: str = Query(default="default", description="排序方式：default/rating/years"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    """Public: search and list verified lawyers."""
    query = select(LawyerProfile).options(
        selectinload(LawyerProfile.firm),
        selectinload(LawyerProfile.third_party_links),
    ).where(LawyerProfile.verify_status == VerifyStatus.APPROVED)

    if keyword:
        query = query.where(
            (LawyerProfile.real_name.ilike(f"%{keyword}%"))
            | (LawyerProfile.bio.ilike(f"%{keyword}%"))
        )
    if specialty:
        # JSON array contains search
        query = query.where(LawyerProfile.specialties.contains(specialty))

    # Count
    count_q = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar() or 0

    # Sort
    if sort_by == "years":
        query = query.order_by(LawyerProfile.practice_years.desc())
    else:
        query = query.order_by(LawyerProfile.id.desc())

    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    profiles = result.scalars().all()

    # Build response with review stats
    items = []
    for p in profiles:
        review_stats = await db.execute(
            select(
                func.count(Review.id),
                func.avg(
                    (Review.rating_professional + Review.rating_speed + Review.rating_attitude) / 3.0
                ),
            ).where(Review.lawyer_id == p.id)
        )
        rc, ra = review_stats.one()

        items.append({
            "id": p.id,
            "real_name": p.real_name,
            "avatar_url": p.avatar_url,
            "practice_years": p.practice_years,
            "specialties": p.specialties,
            "lawyer_type": p.lawyer_type.value if p.lawyer_type else None,
            "verify_status": p.verify_status.value,
            "bio": p.bio,
            "firm_name": p.firm.name if p.firm else None,
            "avg_rating": round(float(ra or 0), 1),
            "review_count": rc or 0,
            "third_party_data": [
                {"platform": l.platform_type, "cases_count": l.scraped_cases_count,
                 "years": l.scraped_years}
                for l in (p.third_party_links or [])
            ],
        })

    return APIResponse(data={"items": items, "total": total, "page": page, "page_size": page_size})


# ==================== Lawyer Profile ====================

@router.get("/profile", response_model=APIResponse[dict])
async def get_my_profile(
    current_user: User = Depends(get_current_lawyer),
    db: AsyncSession = Depends(get_db),
):
    """Get current lawyer's profile."""
    profile = await lawyer_service.get_lawyer_profile(db, current_user.id)
    return APIResponse(
        data={
            "id": profile.id,
            "user_id": profile.user_id,
            "real_name": profile.real_name,
            "cert_number": profile.cert_number,
            "verify_status": profile.verify_status.value,
            "reject_reason": profile.reject_reason,
            "practice_years": profile.practice_years,
            "specialties": profile.specialties,
            "lawyer_type": profile.lawyer_type.value if profile.lawyer_type else None,
            "homepage_phone_public": profile.homepage_phone_public,
            "bio": profile.bio,
            "representative_cases": profile.representative_cases,
            "avatar_url": profile.avatar_url,
            "firm": {
                "id": profile.firm.id,
                "name": profile.firm.name,
            } if profile.firm else None,
            "third_party_links": [
                {"platform_type": l.platform_type, "url": l.url,
                 "scraped_cases_count": l.scraped_cases_count,
                 "scraped_years": l.scraped_years}
                for l in (profile.third_party_links or [])
            ],
        }
    )


@router.put("/profile", response_model=APIResponse[dict])
async def update_profile(
    request: LawyerProfileUpdateRequest,
    current_user: User = Depends(get_current_lawyer),
    db: AsyncSession = Depends(get_db),
):
    """Update lawyer public profile."""
    update_data = request.model_dump(exclude_none=True)
    profile = await lawyer_service.update_lawyer_profile(db, current_user.id, **update_data)
    return APIResponse(data={"id": profile.id}, message="更新成功")


@router.post("/verify", response_model=APIResponse[dict])
async def submit_verification(
    request: LawyerAuthSubmitRequest,
    current_user: User = Depends(get_current_lawyer),
    db: AsyncSession = Depends(get_db),
):
    """Submit real-name verification documents."""
    profile = await lawyer_service.submit_verification(
        db,
        user_id=current_user.id,
        real_name=request.real_name,
        cert_number=request.cert_number,
        id_card_front=request.id_card_front,
        id_card_back=request.id_card_back,
        license_photo=request.license_photo,
        practice_years=request.practice_years,
        specialties=request.specialties,
    )
    return APIResponse(
        data={"verify_status": profile.verify_status.value},
        message="认证材料已提交，待审核",
    )


# ==================== Public Lawyer Homepage ====================

@router.get("/{lawyer_id}/homepage", response_model=APIResponse[dict])
async def get_lawyer_homepage(
    lawyer_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get a lawyer's public homepage."""
    homepage = await lawyer_service.get_lawyer_homepage(db, lawyer_id)
    return APIResponse(data=homepage)


# ==================== Law Firm ====================

@router.post("/firm/register", response_model=APIResponse[dict])
async def register_firm(
    request: LawFirmRegisterRequest,
    current_user: User = Depends(get_current_lawyer),
    db: AsyncSession = Depends(get_db),
):
    """Register a new law firm (lawyer becomes admin)."""
    firm = await lawyer_service.register_law_firm(
        db, current_user.id,
        name=request.name,
        license_photo=request.license_photo,
        credit_code=request.credit_code,
        address=request.address,
        contact_phone=request.contact_phone,
    )
    return APIResponse(data={"firm_id": firm.id, "name": firm.name}, message="律所注册成功，待审核")


@router.post("/firm/join", response_model=APIResponse[dict])
async def join_firm(
    request: JoinFirmRequest,
    current_user: User = Depends(get_current_lawyer),
    db: AsyncSession = Depends(get_db),
):
    """Join an approved law firm."""
    await lawyer_service.join_law_firm(db, current_user.id, request.firm_id)
    return APIResponse(message="申请已提交，待管理员审核")


@router.post("/firm/members/approve", response_model=APIResponse[dict])
async def approve_member(
    request: ApproveMemberRequest,
    current_user: User = Depends(get_current_lawyer),
    db: AsyncSession = Depends(get_db),
):
    """Approve/reject a member application (firm admin only)."""
    profile = await lawyer_service.get_lawyer_profile(db, current_user.id)
    if profile.firm_id is None:
        from app.core.exceptions import ForbiddenException
        raise ForbiddenException("您不属于任何律所")

    await lawyer_service.approve_firm_member(
        db, profile.firm_id, request.member_id, request.approve
    )
    return APIResponse(message="已处理")


@router.delete("/firm/members/{member_id}", response_model=APIResponse[dict])
async def remove_member(
    member_id: int,
    current_user: User = Depends(get_current_lawyer),
    db: AsyncSession = Depends(get_db),
):
    """Remove a member from the law firm."""
    profile = await lawyer_service.get_lawyer_profile(db, current_user.id)
    if profile.firm_id is None:
        from app.core.exceptions import ForbiddenException
        raise ForbiddenException("您不属于任何律所")

    await lawyer_service.remove_firm_member(db, profile.firm_id, member_id)
    return APIResponse(message="成员已移除")


@router.get("/firms", response_model=APIResponse[list])
async def list_firms(db: AsyncSession = Depends(get_db)):
    """List all approved law firms."""
    from sqlalchemy import select as s
    result = await db.execute(s(LawFirm).where(LawFirm.verify_status == VerifyStatus.APPROVED))
    firms = result.scalars().all()
    return APIResponse(data=[{"id": f.id, "name": f.name} for f in firms])


@router.get("/firm/members", response_model=APIResponse[dict])
async def get_firm_members(
    current_user: User = Depends(get_current_lawyer),
    db: AsyncSession = Depends(get_db),
):
    """Get all members of the current lawyer's firm."""
    from sqlalchemy import select as s
    from sqlalchemy.orm import selectinload

    # Get current lawyer's profile to find firm_id
    lp_result = await db.execute(
        s(LawyerProfile).where(LawyerProfile.user_id == current_user.id)
    )
    profile = lp_result.scalar_one_or_none()
    if not profile or not profile.firm_id:
        return APIResponse(data={"members": [], "firm_name": None})

    # Get firm
    firm = await db.get(LawFirm, profile.firm_id)

    # Get all members of the firm
    members_result = await db.execute(
        s(LawyerProfile).options(selectinload(LawyerProfile.user)).where(
            LawyerProfile.firm_id == profile.firm_id
        )
    )
    members = members_result.scalars().all()

    return APIResponse(data={
        "firm_name": firm.name if firm else None,
        "firm_id": profile.firm_id,
        "members": [
            {
                "id": m.id,
                "user_id": m.user_id,
                "real_name": m.real_name,
                "phone": m.user.phone if m.user else "",
                "specialties": m.specialties,
                "verify_status": m.verify_status.value,
                "practice_years": m.practice_years,
            }
            for m in members
        ],
    })


# ==================== Favorites ====================

@router.post("/{lawyer_id}/favorite", response_model=APIResponse[dict])
async def favorite_lawyer(
    lawyer_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Add a lawyer to user's favorites."""
    from sqlalchemy import text
    try:
        await db.execute(text("INSERT INTO user_favorites (user_id, lawyer_id) VALUES (:uid, :lid)"),
                         {"uid": current_user.id, "lid": lawyer_id})
        await db.flush()
        return APIResponse(message="已收藏")
    except Exception:
        return APIResponse(message="已收藏（无需重复操作）")


@router.delete("/{lawyer_id}/favorite", response_model=APIResponse[dict])
async def unfavorite_lawyer(
    lawyer_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Remove a lawyer from favorites."""
    from sqlalchemy import text
    await db.execute(text("DELETE FROM user_favorites WHERE user_id=:uid AND lawyer_id=:lid"),
                     {"uid": current_user.id, "lid": lawyer_id})
    await db.flush()
    return APIResponse(message="已取消收藏")


@router.get("/favorites/list", response_model=APIResponse[dict])
async def list_favorites(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List a user's favorite lawyers."""
    from sqlalchemy import text
    result = await db.execute(text("""
        SELECT lp.id, lp.real_name, lp.specialties, lp.practice_years, lp.verify_status,
               f.created_at as fav_at
        FROM user_favorites f
        JOIN lawyer_profiles lp ON lp.id = f.lawyer_id
        WHERE f.user_id = :uid
        ORDER BY f.created_at DESC
    """), {"uid": current_user.id})
    items = []
    for row in result:
        items.append({
            "id": row.id, "real_name": row.real_name,
            "specialties": row.specialties,
            "practice_years": row.practice_years,
            "verify_status": row.verify_status,
            "favorited_at": row.fav_at.isoformat() if row.fav_at else None,
        })
    return APIResponse(data={"items": items, "total": len(items)})


# ==================== Third-Party Links ====================

@router.post("/third-party-links", response_model=APIResponse[dict])
async def add_third_party_link(
    request: ThirdPartyLinkRequest,
    current_user: User = Depends(get_current_lawyer),
    db: AsyncSession = Depends(get_db),
):
    """Add or update a third-party platform profile link."""
    profile = await lawyer_service.get_lawyer_profile(db, current_user.id)
    link = await lawyer_service.add_third_party_link(
        db, profile.id, request.platform_type, request.url
    )
    return APIResponse(
        data={"id": link.id, "platform_type": link.platform_type, "url": link.url},
        message="添加成功",
    )
