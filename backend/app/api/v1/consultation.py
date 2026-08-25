"""Legal consultation API — booking, privacy calls, pro bono."""
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_current_user, get_current_lawyer, get_current_lawyer_id, get_db
from app.models.user import User
from app.models.lawyer import LawyerProfile
from app.schemas.common import APIResponse
from app.services import consultation_service

router = APIRouter()


@router.post("/bookings", response_model=APIResponse[dict])
async def create_booking(body: dict, current_user: User = Depends(get_current_user),
                         db: AsyncSession = Depends(get_db)):
    from datetime import datetime
    booking = await consultation_service.create_booking(
        db, user_id=current_user.id, lawyer_id=body["lawyer_id"],
        type=body["type"], desired_time=datetime.fromisoformat(body["desired_time"]) if body.get("desired_time") else None,
        description=body.get("description"),
    )
    return APIResponse(data={"id": booking.id, "status": booking.status.value}, message="预约已创建")


@router.get("/bookings", response_model=APIResponse[dict])
async def list_bookings(status: Optional[str] = None, page: int = 1, page_size: int = 20,
                        current_user: User = Depends(get_current_user),
                        db: AsyncSession = Depends(get_db)):
    # If user is a lawyer, show their lawyer-side bookings (filter by lawyer_id)
    # Otherwise show user-side bookings (filter by user_id)
    if current_user.role.value == "LAWYER":
        from app.models.lawyer import LawyerProfile
        from sqlalchemy import select as s
        lp = await db.execute(s(LawyerProfile.id).where(LawyerProfile.user_id == current_user.id))
        lawyer_id = lp.scalar_one_or_none()
        items, total = await consultation_service.list_bookings(
            db, lawyer_id=lawyer_id, status=status, page=page, page_size=page_size
        )
    else:
        items, total = await consultation_service.list_bookings(
            db, user_id=current_user.id, status=status, page=page, page_size=page_size
        )
    # Enrich with user phone numbers
    user_ids = list(set(b.user_id for b in items))
    user_phones = {}
    if user_ids:
        from app.models.user import User as UserModel
        users_result = await db.execute(
            select(UserModel.id, UserModel.phone).where(UserModel.id.in_(user_ids))
        )
        user_phones = {u.id: u.phone for u in users_result}

    # Check which bookings have reviews
    reviewed_ids = set()
    if items:
        from app.models.review import Review
        rev_result = await db.execute(
            select(Review.booking_id).where(Review.booking_id.in_([b.id for b in items]))
        )
        reviewed_ids = {r.booking_id for r in rev_result}

    return APIResponse(data={
        "items": [{"id": b.id, "lawyer_id": b.lawyer_id, "user_id": b.user_id,
                    "user_phone": user_phones.get(b.user_id, ""),
                    "type": b.type.value, "status": b.status.value,
                    "description": b.description,
                    "desired_time": b.desired_time.isoformat() if b.desired_time else None,
                    "privacy_number": b.privacy_number,
                    "has_review": b.id in reviewed_ids,
                    "created_at": b.created_at.isoformat()}
                  for b in items],
        "total": total,
    })


@router.put("/bookings/{booking_id}/confirm", response_model=APIResponse[dict])
async def confirm_booking(booking_id: int,
                          lawyer_id: int = Depends(get_current_lawyer_id),
                          db: AsyncSession = Depends(get_db)):
    b = await consultation_service.confirm_booking(db, booking_id, lawyer_id)
    return APIResponse(data={"status": b.status.value, "privacy_number": b.privacy_number}, message="已确认")


@router.put("/bookings/{booking_id}/complete", response_model=APIResponse[dict])
async def complete_booking(booking_id: int, current_user: User = Depends(get_current_user),
                           db: AsyncSession = Depends(get_db)):
    # Pass correct ID: users.id for regular users, lawyer_profiles.id for lawyers
    uid = current_user.id
    if current_user.role.value == "LAWYER":
        from app.models.lawyer import LawyerProfile
        from sqlalchemy import select as s
        lp = await db.execute(s(LawyerProfile.id).where(LawyerProfile.user_id == current_user.id))
        lid = lp.scalar_one_or_none()
        if lid: uid = lid
    b = await consultation_service.complete_booking(db, booking_id, uid)
    return APIResponse(message="咨询已完成")


@router.put("/bookings/{booking_id}/cancel", response_model=APIResponse[dict])
async def cancel_booking(booking_id: int,
                          current_user: User = Depends(get_current_user),
                          db: AsyncSession = Depends(get_db)):
    """User cancels a consultation booking."""
    from app.models.consultation import ConsultationBooking, ConsultationStatus
    from sqlalchemy import select as s

    result = await db.execute(
        s(ConsultationBooking).where(
            ConsultationBooking.id == booking_id,
            ConsultationBooking.user_id == current_user.id,
        )
    )
    booking = result.scalar_one_or_none()
    if not booking:
        return APIResponse(success=False, message="预约不存在")
    if booking.status.value not in ("PENDING_CONFIRM", "ONGOING"):
        return APIResponse(success=False, message="当前状态不可取消")

    booking.status = ConsultationStatus.CANCELED
    await db.flush()
    return APIResponse(message="预约已取消")


# ── Consultation Discussion ──

@router.post("/bookings/{booking_id}/discussions", response_model=APIResponse[dict])
async def add_discussion(booking_id: int, body: dict,
                          current_user: User = Depends(get_current_user),
                          db: AsyncSession = Depends(get_db)):
    """Add a message to the consultation discussion."""
    from app.models.task import CaseDiscussion
    d = CaseDiscussion(
        case_id=None,  # Not tied to a case (NULL FK)
        user_id=current_user.id,
        content=f"[booking:{booking_id}] {body['content']}",
    )
    db.add(d)
    await db.flush()
    return APIResponse(data={"id": d.id}, message="已发送")


@router.get("/bookings/{booking_id}/discussions", response_model=APIResponse[dict])
async def list_discussions(booking_id: int,
                            current_user: User = Depends(get_current_user),
                            db: AsyncSession = Depends(get_db)):
    """List discussion messages for a consultation."""
    from app.models.task import CaseDiscussion
    from sqlalchemy import select as s
    result = await db.execute(
        s(CaseDiscussion).where(
            CaseDiscussion.content.like(f"[booking:{booking_id}]%"),
        ).order_by(CaseDiscussion.created_at)
    )
    items = result.scalars().all()
    # Get user names for display
    uids = list(set(d.user_id for d in items))
    user_info = {}
    if uids:
        users_res = await db.execute(
            select(User.id, User.phone, User.role).where(User.id.in_(uids))
        )
        for u in users_res:
            name = u.phone or f"用户{u.id}"
            if u.role.value == "LAWYER":
                lp_res = await db.execute(
                    select(LawyerProfile.real_name).where(LawyerProfile.user_id == u.id).limit(1)
                )
                lp_name = lp_res.scalar_one_or_none()
                if lp_name:
                    name = lp_name
            user_info[u.id] = {"phone": u.phone, "name": name}

    return APIResponse(data={
        "items": [{"id": d.id, "user_id": d.user_id,
                    "user_name": user_info.get(d.user_id, {}).get("name", f"用户{d.user_id}"),
                    "user_phone": user_info.get(d.user_id, {}).get("phone", ""),
                    "content": d.content.replace(f"[booking:{booking_id}] ", ""),
                    "created_at": d.created_at.isoformat()} for d in items],
    })


@router.post("/pro-bono/seize", response_model=APIResponse[dict])
async def seize_pro_bono(body: dict, current_user: User = Depends(get_current_user),
                         db: AsyncSession = Depends(get_db)):
    success = await consultation_service.flash_seize_pro_bono(
        db, current_user.id, body["activity_id"]
    )
    if success:
        return APIResponse(message="恭喜！抢到义诊名额")
    else:
        return APIResponse(success=False, message="名额已抢完，下次再来")
