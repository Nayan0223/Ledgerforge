import os

from celery import Celery


redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
celery_app = Celery("ledgerforge", broker=redis_url, backend=redis_url)
celery_app.conf.update(
    task_track_started=True,
    result_expires=60 * 60 * 24,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Asia/Kolkata",
    enable_utc=True,
)
celery_app.autodiscover_tasks(["app"])
