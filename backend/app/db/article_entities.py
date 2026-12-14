"""Database operations for entities extracted from articles."""

from . import topic_read_models as sql

SCHEMA = """
CREATE TABLE IF NOT EXISTS article_entities (
    article_id INTEGER NOT NULL,
    entity_name TEXT NOT NULL,
    entity_type TEXT NOT NULL DEFAULT 'unknown',
    PRIMARY KEY(article_id, entity_name),
    FOREIGN KEY(article_id) REFERENCES articles(id) ON DELETE CASCADE
);
"""
DELETE_FOR_ARTICLE = "DELETE FROM article_entities WHERE article_id = ?"
INSERT_IGNORED = """
INSERT OR IGNORE INTO article_entities (article_id, entity_name, entity_type)
VALUES (?, ?, ?)
"""


def delete_for_article(connection, article_id):
    connection.execute(DELETE_FOR_ARTICLE, (article_id,))


def add_if_missing(connection, article_id, name, entity_type):
    connection.execute(INSERT_IGNORED, (article_id, name, entity_type))


def for_topic(connection, topic_id, limit):
    return connection.execute(sql.TOPIC_ENTITIES, (topic_id, limit)).fetchall()
