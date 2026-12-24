"""Celery worker configuration for production background job processing."""

from celery import Celery
from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "autodm_worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    task_default_retry_delay=5,
)


@celery_app.task(name="autodm.process_webhook_event", bind=True, max_retries=3)
def process_webhook_event_task(self, webhook_event_id: str):
    from app.modules.webhooks.router import _process_webhook_event_bg

    try:
        _process_webhook_event_bg(webhook_event_id)
    except Exception as exc:
        raise self.retry(exc=exc)
