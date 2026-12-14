"""Database operations and reads for topics."""

from datetime import UTC, datetime

from . import topic_read_models as sql

SCHEMA = """
CREATE TABLE IF NOT EXISTS topics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    normalized_name TEXT NOT NULL UNIQUE,
    slug TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
"""
BY_NORMALIZED_NAME = "SELECT id, name, slug FROM topics WHERE normalized_name = ?"
CANDIDATES = "SELECT id, name, slug, normalized_name FROM topics"
BY_SLUG = "SELECT id, name, slug FROM topics WHERE slug = ?"
SLUG_EXISTS = "SELECT 1 FROM topics WHERE slug = ?"
INSERT = """
INSERT INTO topics (name, normalized_name, slug, description, created_at)
VALUES (?, ?, ?, ?, ?)
"""


def find_by_normalized_name(connection, normalized_name):
    return connection.execute(BY_NORMALIZED_NAME, (normalized_name,)).fetchone()


def find_by_slug(connection, slug):
    return connection.execute(BY_SLUG, (slug,)).fetchone()


def list_candidates(connection):
    return connection.execute(CANDIDATES).fetchall()


def slug_exists(connection, slug):
    return connection.execute(SLUG_EXISTS, (slug,)).fetchone() is not None


def create(connection, name, normalized_name, slug, description=""):
    cursor = connection.execute(
        INSERT,
        (name, normalized_name, slug, description, datetime.now(UTC).isoformat()),
    )
    return {"id": cursor.lastrowid, "name": name, "slug": slug}


def list_for_period(connection, period, search):
    return connection.execute(
        sql.LIST_TOPICS, (period, search, f"%{search}%")
    ).fetchall()


def by_slug_for_period(connection, period, slug):
    return connection.execute(sql.TOPIC_BY_SLUG, (period, slug)).fetchone()


def articles_for_topic(connection, topic_id, start, end, order_by, limit=100):
    return connection.execute(
        sql.TOPIC_ARTICLES.format(order_by=order_by),
        (topic_id, start, start, end, limit),
    ).fetchall()


def important_articles(connection, start, end, limit):
    return connection.execute(
        sql.IMPORTANT_ARTICLES, (start, start, end, limit)
    ).fetchall()
