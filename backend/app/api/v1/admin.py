"""Admin API — user management, lawyer/firm verification review."""
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_current_admin, get_db
from app.models.user import User
from app.schemas.common import APIResponse
from app.services import admin_service

router = APIRouter()


@router.get("/users", response_model=APIResponse[dict])
async def list_users(role: Optional[str] = None, page: int = 1, page_size: int = 20,
                     current_user: User = Depends(get_current_admin),
                     db: AsyncSession = Depends(get_db)):
    users, total = await admin_service.list_users(db, role, page, page_size)
    return APIResponse(data={
        "items": [{"id": u.id, "phone": u.phone, "role": u.role.value, "is_active": u.is_active,
                    "created_at": u.created_at.isoformat()} for u in users],
        "total": total,
    })


@router.put("/users/{user_id}/toggle-active", response_model=APIResponse[dict])
async def toggle_user_active(user_id: int, body: dict,
                             current_user: User = Depends(get_current_admin),
                             db: AsyncSession = Depends(get_db)):
    u = await db.get(User, user_id)
    if u: u.is_active = body.get("is_active", True); await db.flush()
    return APIResponse(message="已更新")


@router.get("/lawyers", response_model=APIResponse[dict])
async def list_lawyer_verifications(status: Optional[str] = Query(default="REVIEWING"),
                                    page: int = 1, page_size: int = 20,
                                    current_user: User = Depends(get_current_admin),
                                    db: AsyncSession = Depends(get_db)):
    profiles, total = await admin_service.list_lawyer_verifications(db, status, page, page_size)
    return APIResponse(data={
        "items": [{"id": p.id, "real_name": p.real_name, "cert_number": p.cert_number,
                    "verify_status": p.verify_status.value, "firm_name": p.firm.name if p.firm else None,
                    "updated_at": p.updated_at.isoformat()} for p in profiles],
        "total": total,
    })


@router.put("/lawyers/{lawyer_id}/verify", response_model=APIResponse[dict])
async def verify_lawyer(lawyer_id: int, body: dict,
                        current_user: User = Depends(get_current_admin),
                        db: AsyncSession = Depends(get_db)):
    await admin_service.review_lawyer_verification(
        db, lawyer_id, body.get("approve", True), body.get("reject_reason", "")
    )
    return APIResponse(message="审核完成")


@router.put("/firms/{firm_id}/verify", response_model=APIResponse[dict])
async def verify_firm(firm_id: int, body: dict,
                      current_user: User = Depends(get_current_admin),
                      db: AsyncSession = Depends(get_db)):
    await admin_service.review_firm(db, firm_id, body.get("approve", True), body.get("reject_reason", ""))
    return APIResponse(message="审核完成")


@router.get("/firms", response_model=APIResponse[dict])
async def list_firms(status: Optional[str] = Query(default=None),
                      page: int = 1, page_size: int = 20,
                      current_user: User = Depends(get_current_admin),
                      db: AsyncSession = Depends(get_db)):
    """List law firms with optional status filter."""
    from sqlalchemy import select, func
    from app.models.lawyer import LawFirm, LawyerProfile
    from sqlalchemy.orm import selectinload

    query = select(LawFirm).options(selectinload(LawFirm.members))
    if status:
        query = query.where(LawFirm.verify_status == status)
    count_q = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar() or 0
    query = query.order_by(LawFirm.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    firms = result.scalars().all()
    return APIResponse(data={
        "items": [{"id": f.id, "name": f.name, "credit_code": f.credit_code,
                    "address": f.address, "contact_phone": f.contact_phone,
                    "verify_status": f.verify_status.value, "reject_reason": f.reject_reason,
                    "member_count": len(f.members) if f.members else 0,
                    "created_at": f.created_at.isoformat()} for f in firms],
        "total": total,
    })


@router.put("/plans/{plan_id}", response_model=APIResponse[dict])
async def update_plan(plan_id: int, body: dict,
                      current_user: User = Depends(get_current_admin),
                      db: AsyncSession = Depends(get_db)):
    from app.models.order import SubscriptionPlan
    from decimal import Decimal
    import json
    plan = await db.get(SubscriptionPlan, plan_id)
    if not plan: return APIResponse(success=False, message="套餐不存在")
    for field in ["name","tier","description","doc_gen_limit","case_limit","member_limit","duration_days"]:
        if field in body and body[field] is not None:
            setattr(plan, field, body[field])
    if "price" in body: plan.price = Decimal(str(body["price"]))
    if "original_price" in body and body["original_price"]: plan.original_price = Decimal(str(body["original_price"]))
    if "is_active" in body: plan.is_active = body["is_active"]
    if "features" in body: plan.features = json.dumps(body["features"], ensure_ascii=False) if isinstance(body["features"], list) else body["features"]
    await db.flush()
    return APIResponse(message="已更新")
