"""Database operations for calculated topic metrics."""

from . import topic_read_models as sql

SCHEMA = """
CREATE TABLE IF NOT EXISTS topic_metrics (
    topic_id INTEGER NOT NULL,
    period TEXT NOT NULL,
    article_count INTEGER NOT NULL DEFAULT 0,
    source_count INTEGER NOT NULL DEFAULT 0,
    hotness_score REAL NOT NULL DEFAULT 0,
    trend TEXT NOT NULL DEFAULT 'Stable',
    calculated_at TEXT NOT NULL,
    PRIMARY KEY(topic_id, period),
    FOREIGN KEY(topic_id) REFERENCES topics(id) ON DELETE CASCADE
);
"""


def for_period(connection, start, end):
    return connection.execute(sql.TOPIC_METRICS, (start, start, end)).fetchall()


def previous_article_count(connection, topic_id, start, end):
    return connection.execute(
        sql.PREVIOUS_ARTICLE_COUNT, (topic_id, start, end)
    ).fetchone()[0]


def article_dates(connection, topic_id, start, end):
    return connection.execute(
        sql.TOPIC_ARTICLE_DATES, (topic_id, start, start, end)
    ).fetchall()


def previous_metric(connection, topic_id, period):
    return connection.execute(sql.PREVIOUS_METRIC, (topic_id, period)).fetchone()


def save(
    connection,
    *,
    topic_id,
    period,
    article_count,
    source_count,
    hotness_score,
    trend,
    calculated_at,
):
    values = (
        topic_id,
        period,
        article_count,
        source_count,
        hotness_score,
        trend,
        calculated_at,
    )
    connection.execute(sql.UPSERT_METRIC, values)
