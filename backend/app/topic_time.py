"""Shared time-window helpers for topic views and metric calculations."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from .config import settings

PERIODS = frozenset({"today", "24h", "7d", "all"})


@dataclass(frozen=True)
class TimeWindow:
    start: datetime | None
    end: datetime
    duration_seconds: float


def normalize_period(period, default="today"):
    return period if period in PERIODS else default


def period_window(period, now=None):
    now = now or datetime.now(UTC)
    period = normalize_period(period)

    if period == "today":
        local_now = now.astimezone(ZoneInfo(settings.app_timezone))
        local_midnight = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
        start = local_midnight.astimezone(UTC)
    elif period == "24h":
        start = now - timedelta(hours=24)
    elif period == "7d":
        start = now - timedelta(days=7)
    else:
        start = None

    duration = (now - start).total_seconds() if start else 30 * 86400
    return TimeWindow(start, now, max(duration, 3600))
