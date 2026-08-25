"""Async notification tasks — push notifications, deadline reminders."""
import logging
from datetime import datetime, timedelta, timezone

from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="app.tasks.notification_tasks.push_notification")
def push_notification(notification_id: int):
    """Push a notification via WebSocket to the target user.

    This is called after a notification record is created in the DB.
    It sends the notification payload over the active WebSocket connection
    if the user is online.
    """
    import asyncio

    async def _run():
        from app.core.database import AsyncSessionLocal
        from app.models.notification import Notification

        async with AsyncSessionLocal() as db:
            notif = await db.get(Notification, notification_id)
            if notif is None:
                logger.warning(f"Notification {notification_id} not found")
                return

            # Send via WebSocket if user is connected
            try:
                from app.services.notification_service import websocket_manager

                payload = {
                    "id": notif.id,
                    "type": notif.type,
                    "title": notif.title,
                    "content": notif.content,
                    "related_type": notif.related_type,
                    "related_id": notif.related_id,
                    "created_at": notif.created_at.isoformat(),
                }
                await websocket_manager.send_to_user(notif.user_id, payload)
                logger.info(f"Notification {notification_id} pushed to user {notif.user_id}")
            except Exception as e:
                logger.warning(f"WebSocket push failed for user {notif.user_id}: {e}")

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_run())
    finally:
        loop.close()


@celery_app.task(name="app.tasks.notification_tasks.check_deadline_reminders")
def check_deadline_reminders():
    """Periodic task: check for upcoming case deadlines and create reminder
    notifications.

    Scans case_timeline_nodes for deadlines within the next 3 days.
    Creates a notification for each lawyer with upcoming deadlines.
    """
    import asyncio

    async def _run():
        from app.core.database import AsyncSessionLocal
        from app.models.case import Case, CaseTimelineNode, CaseStatus
        from app.models.notification import Notification
        from sqlalchemy import select

        now = datetime.now(timezone.utc)
        three_days = now + timedelta(days=3)

        async with AsyncSessionLocal() as db:
            # Find timeline nodes with deadlines in the next 3 days
            result = await db.execute(
                select(CaseTimelineNode, Case)
                .join(Case, Case.id == CaseTimelineNode.case_id)
                .where(
                    CaseTimelineNode.scheduled_date.between(
                        now.date(), three_days.date()
                    ),
                    CaseTimelineNode.actual_date.is_(None),
                    Case.status == CaseStatus.ACTIVE,
                )
            )
            rows = result.all()
            logger.info(f"Found {len(rows)} upcoming deadlines in next 3 days")

            # Group by lawyer
            lawyer_deadlines: dict[int, list[dict]] = {}
            for node, case in rows:
                if case.lawyer_id not in lawyer_deadlines:
                    lawyer_deadlines[case.lawyer_id] = []
                days_left = (node.scheduled_date - now.date()).days
                lawyer_deadlines[case.lawyer_id].append({
                    "node_name": node.node_name,
                    "case_name": case.case_name,
                    "scheduled_date": node.scheduled_date.isoformat(),
                    "days_left": days_left,
                    "case_id": case.id,
                })

            # Create notifications
            created = 0
            for lawyer_id, deadlines in lawyer_deadlines.items():
                urgent = [d for d in deadlines if d["days_left"] <= 1]
                normal = [d for d in deadlines if d["days_left"] > 1]

                title_parts = []
                if urgent:
                    title_parts.append(f"{len(urgent)}项已到期/今日截止")
                if normal:
                    title_parts.append(f"{len(normal)}项3日内截止")

                notification = Notification(
                    user_id=lawyer_id,
                    type="DEADLINE_REMINDER",
                    title="案件节点到期提醒",
                    content=f"您有{'、'.join(title_parts)}。"
                            + "".join([f"\n• {d['case_name']} - {d['node_name']} ({d['scheduled_date']})"
                                       for d in deadlines[:5]])
                            + ("\n..." if len(deadlines) > 5 else ""),
                    related_type="case",
                    related_id=deadlines[0]["case_id"] if deadlines else None,
                    extra_data={"deadlines": deadlines},
                )
                db.add(notification)
                created += 1

            await db.flush()
            logger.info(f"Created {created} deadline reminder notifications")

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_run())
    finally:
        loop.close()


@celery_app.task(name="app.tasks.notification_tasks.push_law_update")
def push_law_update(regulation_id: int):
    """When a new regulation is published, notify lawyers whose active cases
    match the regulation category."""
    import asyncio

    async def _run():
        from app.core.database import AsyncSessionLocal
        from app.models.knowledge import Regulation
        from app.models.case import Case, CaseStatus
        from app.models.notification import Notification
        from sqlalchemy import select

        async with AsyncSessionLocal() as db:
            reg = await db.get(Regulation, regulation_id)
            if reg is None:
                logger.warning(f"Regulation {regulation_id} not found")
                return

            # Find cases with matching cause_of_action or category
            result = await db.execute(
                select(Case).where(
                    Case.status == CaseStatus.ACTIVE,
                    Case.cause_of_action.like(f"%{reg.category}%")
                )
            )
            affected_cases = result.scalars().all()

            # Notify each affected lawyer
            notified_lawyers = set()
            for case in affected_cases:
                if case.lawyer_id in notified_lawyers:
                    continue
                notified_lawyers.add(case.lawyer_id)

                notification = Notification(
                    user_id=case.lawyer_id,
                    type="LAW_UPDATE",
                    title=f"法规更新：{reg.title}",
                    content=f"新法规「{reg.title}」已发布，可能影响您的案件「{case.case_name}」。"
                            f"请及时关注法规变更。",
                    related_type="regulation",
                    related_id=regulation_id,
                )
                db.add(notification)

            await db.flush()
            logger.info(f"Notified {len(notified_lawyers)} lawyers about regulation {regulation_id}")

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_run())
    finally:
        loop.close()
