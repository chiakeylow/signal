"""Database operations for generated daily briefings."""

SCHEMA = """
CREATE TABLE IF NOT EXISTS briefings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    content_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""
INSERT = "INSERT INTO briefings (title, content_json, created_at) VALUES (?, ?, ?)"
LIST = "SELECT id, title, content_json, created_at FROM briefings ORDER BY id DESC LIMIT ?"
BY_ID = "SELECT id, title, content_json, created_at FROM briefings WHERE id = ?"


def create(connection, title, content_json, created_at):
    return connection.execute(INSERT, (title, content_json, created_at))


def list_recent(connection, limit):
    return connection.execute(LIST, (limit,)).fetchall()


def get(connection, briefing_id):
    return connection.execute(BY_ID, (briefing_id,)).fetchone()
