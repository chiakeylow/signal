"""Database operations for AI analysis records."""

SCHEMA = """
CREATE TABLE IF NOT EXISTS analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    article_id INTEGER NOT NULL UNIQUE,
    summary TEXT NOT NULL,
    category TEXT NOT NULL,
    relevance_score INTEGER NOT NULL DEFAULT 0,
    importance_score INTEGER NOT NULL DEFAULT 0,
    why_it_matters TEXT NOT NULL,
    key_points_json TEXT NOT NULL DEFAULT '[]',
    tags_json TEXT NOT NULL DEFAULT '[]',
    entities_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    FOREIGN KEY(article_id) REFERENCES articles(id) ON DELETE CASCADE
);
"""

UPSERT = """
INSERT INTO analyses (
    article_id, summary, category, relevance_score, importance_score,
    why_it_matters, key_points_json, tags_json, entities_json, created_at
)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(article_id) DO UPDATE SET
    summary = excluded.summary, category = excluded.category,
    relevance_score = excluded.relevance_score,
    importance_score = excluded.importance_score,
    why_it_matters = excluded.why_it_matters,
    key_points_json = excluded.key_points_json,
    tags_json = excluded.tags_json, entities_json = excluded.entities_json,
    created_at = excluded.created_at
"""


def save(
    connection,
    *,
    article_id,
    summary,
    category,
    relevance_score,
    importance_score,
    why_it_matters,
    key_points_json,
    tags_json,
    entities_json,
    created_at,
):
    values = (
        article_id,
        summary,
        category,
        relevance_score,
        importance_score,
        why_it_matters,
        key_points_json,
        tags_json,
        entities_json,
        created_at,
    )
    connection.execute(UPSERT, values)
