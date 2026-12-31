import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "nexus.settings")

app = Celery("nexus")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

# Needs a "beat" process running next to the worker: celery -A nexus beat
app.conf.beat_schedule = {
    "requeue_stuck_evidence": {"task": "processing.requeue_stuck_evidence", "schedule": crontab(hour=2, minute=0)},
    "purge_expired_sessions": {"task": "processing.purge_expired_sessions", "schedule": crontab(hour=2, minute=15)},
}
