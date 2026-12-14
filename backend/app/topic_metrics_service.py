"""Topic volume, recency, and trend calculations."""

from datetime import UTC, datetime, timedelta

from .db import get_connection
from .db import topic_metrics as topic_metrics_db
from .topic_time import normalize_period, period_window

METRIC_PERIODS = ("today", "24h", "7d", "all")
HOTNESS_VOLUME_CAP = 5
HOTNESS_SOURCE_CAP = 4


def _parse_article_date(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _previous_article_count(connection, topic_id, window):
    previous_start = window.start - timedelta(seconds=window.duration_seconds)
    return topic_metrics_db.previous_article_count(
        connection, topic_id, previous_start.isoformat(), window.start.isoformat()
    )


def _topic_recency_score(connection, topic_id, window):
    start = window.start.isoformat() if window.start else None
    rows = topic_metrics_db.article_dates(
        connection, topic_id, start, window.end.isoformat()
    )
    ages = []
    for row in rows:
        published_at = _parse_article_date(row["published_at"])
        if published_at:
            age = max(0.0, (window.end - published_at).total_seconds())
            ages.append(max(0.0, 1.0 - age / window.duration_seconds))
    return (sum(ages) / len(ages) * 100) if ages else 0.0


def _growth_score(current_count, previous_count):
    score = 50 + 50 * (current_count - previous_count) / max(previous_count + 2, 1)
    return min(100.0, max(0.0, score))


def _hotness_score(row, max_count, max_sources, growth, recency):
    count = row["article_count"]
    source_count = row["source_count"]
    volume = 0.5 * (count / max_count * 100)
    volume += 0.5 * min(100.0, count / HOTNESS_VOLUME_CAP * 100)
    source_diversity = 0.5 * (source_count / max_sources * 100)
    source_diversity += 0.5 * min(100.0, source_count / HOTNESS_SOURCE_CAP * 100)
    importance = min(100.0, max(0.0, float(row["avg_importance"] or 0) * 10))

    coverage_score = 0.6 * volume + 0.4 * growth
    return round(
        0.35 * coverage_score
        + 0.30 * source_diversity
        + 0.20 * recency
        + 0.15 * importance,
        1,
    )


def _trend(current_score, previous_score):
    if previous_score is None:
        return "Stable"
    delta = current_score - float(previous_score)
    if delta >= 5:
        return "Rising"
    if delta <= -5:
        return "Cooling"
    return "Stable"


def recalculate_topic_metrics(period="today"):
    period = normalize_period(period)
    window = period_window(period)
    start = window.start.isoformat() if window.start else None

    with get_connection() as connection:
        topic_rows = topic_metrics_db.for_period(
            connection, start, window.end.isoformat()
        )
        max_count = max((row["article_count"] for row in topic_rows), default=0) or 1
        max_sources = max((row["source_count"] for row in topic_rows), default=0) or 1
        metrics = []

        for row in topic_rows:
            count = row["article_count"]
            source_count = row["source_count"]
            previous_count = (
                _previous_article_count(connection, row["id"], window)
                if window.start and count
                else 0
            )
            growth = _growth_score(count, previous_count) if count else 50.0
            recency = (
                _topic_recency_score(connection, row["id"], window) if count else 0.0
            )
            hotness = _hotness_score(row, max_count, max_sources, growth, recency)

            previous_metric = topic_metrics_db.previous_metric(
                connection, row["id"], period
            )
            trend = _trend(
                hotness, previous_metric["hotness_score"] if previous_metric else None
            )
            calculated_at = window.end.isoformat()

            topic_metrics_db.save(
                connection,
                topic_id=row["id"],
                period=period,
                article_count=count,
                source_count=source_count,
                hotness_score=hotness,
                trend=trend,
                calculated_at=calculated_at,
            )
            metrics.append(
                {
                    "topic_id": row["id"],
                    "article_count": count,
                    "source_count": source_count,
                    "hotness_score": hotness,
                    "trend": trend,
                }
            )

    return metrics
