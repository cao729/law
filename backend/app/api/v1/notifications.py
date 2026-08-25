"""Notification API — list, mark-read, unread count, WebSocket info."""
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.common import APIResponse
from app.services import notification_service

router = APIRouter()


@router.get("/", response_model=APIResponse[dict])
async def list_notifications(
    is_read: Optional[bool] = Query(default=None),
    type: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List current user's notifications."""
    items, total = await notification_service.list_notifications(
        db, current_user.id, is_read, type, page, page_size
    )
    return APIResponse(data={
        "items": [
            {
                "id": n.id, "type": n.type, "title": n.title,
                "content": n.content, "is_read": n.is_read,
                "related_type": n.related_type, "related_id": n.related_id,
                "created_at": n.created_at.isoformat(),
            }
            for n in items
        ],
        "total": total, "page": page, "page_size": page_size,
    })


@router.get("/unread-count", response_model=APIResponse[dict])
async def get_unread_count(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get unread notification count."""
    count = await notification_service.get_unread_count(db, current_user.id)
    return APIResponse(data={"unread_count": count})


@router.put("/{notification_id}/read", response_model=APIResponse[dict])
async def mark_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Mark a single notification as read."""
    await notification_service.mark_as_read(db, current_user.id, notification_id)
    return APIResponse(message="已标为已读")


@router.put("/read-all", response_model=APIResponse[dict])
async def mark_all_read(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Mark all notifications as read."""
    count = await notification_service.mark_all_as_read(db, current_user.id)
    return APIResponse(data={"updated_count": count}, message=f"已全部标为已读，共{count}条")
