"""Database operations for topic specific briefings."""

from . import topic_read_models as sql

SCHEMA = """
CREATE TABLE IF NOT EXISTS topic_briefings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id INTEGER NOT NULL,
    period TEXT NOT NULL,
    period_start TEXT,
    period_end TEXT NOT NULL,
    content_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(topic_id) REFERENCES topics(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_topic_briefings_topic
    ON topic_briefings(topic_id, created_at DESC);
"""
INSERT = """
INSERT INTO topic_briefings
    (topic_id, period, period_start, period_end, content_json, created_at)
VALUES (?, ?, ?, ?, ?, ?)
"""


def create(
    connection,
    topic_id,
    period,
    period_start,
    period_end,
    content_json,
    created_at,
):
    values = (topic_id, period, period_start, period_end, content_json, created_at)
    return connection.execute(INSERT, values)


def for_topic(connection, topic_id, limit):
    return connection.execute(sql.TOPIC_BRIEFINGS, (topic_id, limit)).fetchall()
