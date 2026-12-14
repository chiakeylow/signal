"""Database operations for the reader's saved interests."""

SCHEMA = """
CREATE TABLE IF NOT EXISTS preferences (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    interests_json TEXT NOT NULL
);
"""
GET = "SELECT interests_json FROM preferences WHERE id = 1"
UPSERT = """
INSERT INTO preferences (id, interests_json) VALUES (1, ?)
ON CONFLICT(id) DO UPDATE SET interests_json = excluded.interests_json
"""


def get(connection):
    return connection.execute(GET).fetchone()


def save(connection, interests_json):
    connection.execute(UPSERT, (interests_json,))
