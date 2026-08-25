"""Notification service — CRUD, WebSocket push, and real-time messaging."""
import json
import logging
from datetime import datetime
from typing import Any

from sqlalchemy import select, func, update
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import WebSocket

from app.models.notification import Notification

logger = logging.getLogger(__name__)

# WebSocket connection manager
_active_connections: dict[int, list[WebSocket]] = {}


class WebSocketManager:
    """Manage WebSocket connections per user."""

    @staticmethod
    async def connect(user_id: int, websocket: WebSocket):
        await websocket.accept()
        connections = _active_connections.setdefault(user_id, [])
        connections.append(websocket)
        logger.info(f"WS connected: user={user_id}, total_connections={len(connections)}")

    @staticmethod
    async def disconnect(user_id: int, websocket: WebSocket):
        connections = _active_connections.get(user_id, [])
        if websocket in connections:
            connections.remove(websocket)
        if not connections:
            _active_connections.pop(user_id, None)
        logger.info(f"WS disconnected: user={user_id}")

    @staticmethod
    async def send_to_user(user_id: int, message: dict):
        """Push a JSON message to a specific user."""
        connections = _active_connections.get(user_id, [])
        dead: list[WebSocket] = []
        for ws in connections:
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            await WebSocketManager.disconnect(user_id, ws)

    @staticmethod
    async def broadcast_type(notification_type: str, message: dict):
        """Broadcast to ALL connected users (use sparingly — e.g. system notice)."""
        for user_id in list(_active_connections.keys()):
            await WebSocketManager.send_to_user(user_id, message)

    @staticmethod
    def is_connected(user_id: int) -> bool:
        return user_id in _active_connections and len(_active_connections[user_id]) > 0


ws_manager = WebSocketManager()


# ==================== Notification CRUD ====================


async def create_notification(
    db: AsyncSession,
    user_id: int,
    type: str,
    title: str,
    content: str,
    related_type: str | None = None,
    related_id: int | None = None,
    extra_data: dict | None = None,
    push_ws: bool = True,
) -> Notification:
    """Create a notification and optionally push via WebSocket."""
    notif = Notification(
        user_id=user_id,
        type=type,
        title=title,
        content=content,
        related_type=related_type,
        related_id=related_id,
        extra_data=extra_data,
    )
    db.add(notif)
    await db.flush()

    # Push via WebSocket if user is online
    if push_ws and ws_manager.is_connected(user_id):
        await ws_manager.send_to_user(user_id, {
            "event": "notification.new",
            "data": {
                "id": notif.id,
                "type": notif.type,
                "title": notif.title,
                "content": notif.content,
                "related_type": notif.related_type,
                "related_id": notif.related_id,
                "created_at": notif.created_at.isoformat(),
            },
        })

    return notif


async def list_notifications(
    db: AsyncSession,
    user_id: int,
    is_read: bool | None = None,
    type: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Notification], int]:
    """List notifications for a user with filters."""
    query = select(Notification).where(Notification.user_id == user_id)
    if is_read is not None:
        query = query.where(Notification.is_read == is_read)
    if type:
        query = query.where(Notification.type == type)

    # Count
    count_q = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar() or 0

    query = query.order_by(Notification.created_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    return list(result.scalars().all()), total


async def mark_as_read(db: AsyncSession, user_id: int, notification_id: int) -> None:
    """Mark a single notification as read."""
    await db.execute(
        update(Notification)
        .where(Notification.id == notification_id, Notification.user_id == user_id)
        .values(is_read=True)
    )


async def mark_all_as_read(db: AsyncSession, user_id: int) -> int:
    """Mark all of a user's notifications as read. Returns count updated."""
    result = await db.execute(
        update(Notification)
        .where(Notification.user_id == user_id, Notification.is_read == False)
        .values(is_read=True)
    )
    await db.flush()
    return result.rowcount


async def get_unread_count(db: AsyncSession, user_id: int) -> int:
    """Get unread notification count for a user."""
    result = await db.execute(
        select(func.count(Notification.id)).where(
            Notification.user_id == user_id,
            Notification.is_read == False,
        )
    )
    return result.scalar() or 0
