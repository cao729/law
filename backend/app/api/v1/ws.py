"""WebSocket endpoint for real-time notifications."""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query

from app.api.deps import get_db
from app.core.security import decode_token
from app.services.notification_service import ws_manager

router = APIRouter()


@router.websocket("/ws/notifications")
async def websocket_notifications(
    websocket: WebSocket,
    token: str = Query(...),
):
    """WebSocket endpoint for real-time notification push.

    Connect with: ws://host/ws/notifications?token=<access_token>
    """
    # Validate token
    payload = decode_token(token)
    if payload is None or payload.get("type") != "access":
        await websocket.close(code=4001, reason="Invalid or expired token")
        return

    user_id = int(payload.get("sub", 0))
    if not user_id:
        await websocket.close(code=4001, reason="Invalid token payload")
        return

    # Register connection
    await ws_manager.connect(user_id, websocket)

    # Send connection confirmation
    await websocket.send_json({
        "event": "connected",
        "data": {"user_id": user_id, "message": "WebSocket已连接"},
    })

    try:
        # Keep connection alive, handle client messages
        while True:
            data = await websocket.receive_json()
            event_type = data.get("event", "")

            if event_type == "ping":
                await websocket.send_json({"event": "pong", "timestamp": data.get("timestamp")})
            elif event_type == "mark_read":
                # Client requests to mark a notification as read
                pass  # Handled via REST API
    except WebSocketDisconnect:
        pass
    finally:
        await ws_manager.disconnect(user_id, websocket)
