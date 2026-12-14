"""Database operations for article to topic relationships."""

from . import topic_read_models as sql

SCHEMA = """
CREATE TABLE IF NOT EXISTS article_topics (
    article_id INTEGER NOT NULL,
    topic_id INTEGER NOT NULL,
    confidence REAL NOT NULL DEFAULT 0.5,
    PRIMARY KEY(article_id, topic_id),
    FOREIGN KEY(article_id) REFERENCES articles(id) ON DELETE CASCADE,
    FOREIGN KEY(topic_id) REFERENCES topics(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_article_topics_topic
    ON article_topics(topic_id, article_id);
"""
DELETE_FOR_ARTICLE = "DELETE FROM article_topics WHERE article_id = ?"
INSERT = "INSERT INTO article_topics (article_id, topic_id, confidence) VALUES (?, ?, ?)"
INSERT_IGNORED = """
INSERT OR IGNORE INTO article_topics (article_id, topic_id, confidence)
VALUES (?, ?, ?)
"""


def delete_for_article(connection, article_id):
    connection.execute(DELETE_FOR_ARTICLE, (article_id,))


def link(connection, article_id, topic_id, confidence):
    connection.execute(INSERT, (article_id, topic_id, confidence))


def link_if_missing(connection, article_id, topic_id, confidence):
    connection.execute(INSERT_IGNORED, (article_id, topic_id, confidence))


def legacy_articles(connection):
    return connection.execute(sql.LEGACY_ARTICLES).fetchall()
