"""Celery application configuration for async task processing."""
from celery import Celery

from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "lawcloud",
    broker=settings.CELERY_BROKER_URL or settings.RABBITMQ_URL,
    backend=settings.CELERY_RESULT_BACKEND or f"{settings.REDIS_URL}/1",
    include=[
        "app.tasks.notification_tasks",
        "app.tasks.document_tasks",
        "app.tasks.payment_tasks",
        "app.tasks.sync_tasks",
    ],
)

# Celery configuration
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Shanghai",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes max per task
    task_soft_time_limit=20 * 60,  # 20 minutes soft limit
    worker_max_tasks_per_child=100,
    worker_prefetch_multiplier=1,
    # Dead letter queue for failed tasks
    task_acks_late=True,
    task_reject_on_worker_lost=True,
)

# Periodic tasks (Celery Beat schedule)
celery_app.conf.beat_schedule = {
    "sync-third-party-data": {
        "task": "app.tasks.sync_tasks.sync_third_party_data",
        "schedule": 86400.0,  # Every 24 hours
    },
    "recalculate-lawyer-tags": {
        "task": "app.tasks.sync_tasks.recalculate_lawyer_tags",
        "schedule": 3600.0,  # Every hour
    },
    "cancel-expired-orders": {
        "task": "app.tasks.payment_tasks.cancel_expired_orders",
        "schedule": 60.0,  # Every minute
    },
    "check-deadline-reminders": {
        "task": "app.tasks.notification_tasks.check_deadline_reminders",
        "schedule": 3600.0,  # Every hour
    },
}
