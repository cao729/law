"""Compliance API — conflict of interest check, audit logs."""
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_current_lawyer, get_db
from app.models.user import User
from app.schemas.common import APIResponse
from app.services import compliance_service

router = APIRouter()


@router.post("/conflict-check", response_model=APIResponse[dict])
async def conflict_check(body: dict, current_user: User = Depends(get_current_lawyer),
                         db: AsyncSession = Depends(get_db)):
    result = await compliance_service.check_conflict_of_interest(
        db, current_user.id, body["opponent_name"], body.get("opponent_lawyer")
    )
    if result["has_conflict"]:
        return APIResponse(success=False, data=result,
                           message=f"发现 {len(result['matches'])} 条利益冲突记录", error_code="CONFLICT")
    return APIResponse(data=result, message="未发现冲突")


@router.get("/audit-logs", response_model=APIResponse[dict])
async def list_audit_logs(
    operator_id: Optional[int] = None, target_type: Optional[str] = None,
    target_id: Optional[str] = None, page: int = 1, page_size: int = 50,
    current_user: User = Depends(get_current_lawyer),
    db: AsyncSession = Depends(get_db),
):
    # Lawyers see only their own logs; admins see all
    op_id = operator_id if current_user.role.value == "ADMIN" else (operator_id or current_user.id)
    items, total = await compliance_service.list_audit_logs(
        db, op_id, target_type, target_id, page, page_size
    )
    # Enrich with names
    enriched = []
    # Batch fetch user phones
    uids = list(set(l.operator_id for l in items))
    phones = {}
    if uids:
        from app.models.user import User as U
        from app.models.lawyer import LawyerProfile
        ur = await db.execute(select(U.id, U.phone).where(U.id.in_(uids)))
        for u in ur:
            lp_r = await db.execute(select(LawyerProfile.real_name).where(LawyerProfile.user_id == u.id).limit(1))
            lp = lp_r.scalar_one_or_none()
            phones[u.id] = lp or u.phone or str(u.id)

    for l in items:
        name = ""
        try:
            if l.target_type == "document":
                from app.models.document import Document
                d = await db.get(Document, int(l.target_id))
                name = d.title if d else ""
            elif l.target_type == "case":
                from app.models.case import Case
                c = await db.get(Case, int(l.target_id))
                name = c.case_name if c else ""
        except Exception:
            pass
        enriched.append({"id": l.id, "operator_id": l.operator_id,
                         "operator_name": phones.get(l.operator_id, str(l.operator_id)),
                         "action": l.action,
                         "target_type": l.target_type, "target_id": l.target_id,
                         "target_name": name, "ip_address": l.ip_address,
                         "created_at": l.created_at.isoformat()})

    return APIResponse(data={"items": enriched, "total": total})


@router.get("/audit-integrity", response_model=APIResponse[dict])
async def verify_integrity(day: str = Query(...),
                           db: AsyncSession = Depends(get_db)):
    result = await compliance_service.verify_audit_integrity(db, day)
    return APIResponse(data=result)
