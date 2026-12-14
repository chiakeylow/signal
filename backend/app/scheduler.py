import logging
import threading
from datetime import datetime
from functools import partial

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from .ai_service import analyze_pending
from .briefing_service import generate_briefing
from .config import settings
from .news import collect_news
from .topic_metrics_service import recalculate_topic_metrics

logger = logging.getLogger(__name__)

scheduler = BackgroundScheduler(timezone=settings.app_timezone)
_pipeline_lock = threading.Lock()

_REFRESH_TASKS = (
    ("collection", collect_news),
    ("classification", partial(analyze_pending, limit=50)),
)
_DAILY_TASKS = (*_REFRESH_TASKS, ("daily briefing", generate_briefing))


def _daily_pipeline():
    _run_pipeline("daily pipeline", _DAILY_TASKS)


def _refresh_pipeline():
    _run_pipeline("topic refresh", _REFRESH_TASKS)


def _run_pipeline(name, tasks):
    if not _pipeline_lock.acquire(blocking=False):
        logger.warning(
            "Skipping %s because another scheduled pipeline is still running", name
        )
        return

    try:
        for label, task in tasks:
            try:
                task()
            except Exception:
                logger.exception("Scheduled %s task failed", label)
        _refresh_metrics()
    finally:
        _pipeline_lock.release()


def _refresh_metrics():
    for period in ("today", "24h", "7d", "all"):
        try:
            recalculate_topic_metrics(period)
        except Exception:
            logger.exception("Could not refresh %s topic metrics", period)


def start_scheduler():
    if scheduler.running:
        return
    scheduler.add_job(
        _refresh_pipeline,
        "interval",
        minutes=max(5, settings.collect_interval_minutes),
        next_run_time=datetime.now(scheduler.timezone),
        id="rss_collection",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        _daily_pipeline,
        CronTrigger(
            hour=settings.daily_briefing_hour,
            minute=settings.daily_briefing_minute,
            timezone=settings.app_timezone,
        ),
        id="daily_briefing",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    scheduler.start()


def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown(wait=False)
