"""Database operations for RSS sources."""

SCHEMA = """
CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL DEFAULT 'General',
    enabled INTEGER NOT NULL DEFAULT 1
);
"""

UPSERT = """
INSERT INTO sources (name, url, category, enabled)
VALUES (?, ?, ?, 1)
ON CONFLICT(url) DO UPDATE SET name = excluded.name, category = excluded.category
"""
LIST = "SELECT id, name, url, category, enabled FROM sources ORDER BY name"


def upsert(connection, name, url, category):
    connection.execute(UPSERT, (name, url, category))


def list_all(connection):
    return connection.execute(LIST).fetchall()
